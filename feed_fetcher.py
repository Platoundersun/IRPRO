"""Feed ingestion service — fetches RSS/JSON feeds and upserts raw documents."""
import hashlib
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional
from xml.etree import ElementTree as ET

import requests
from sqlalchemy.orm import Session
from app.db.db import SessionLocal
from app.db.models import Source, RawDoc, Tenant

logger = logging.getLogger(__name__)


class FeedFetcher:
    """Fetches and parses RSS/JSON feeds."""
    
    REQUEST_TIMEOUT = 20
    
    @staticmethod
    def fetch_rss(source: Source) -> List[Dict]:
        """Fetch and parse RSS/XML feed."""
        try:
            resp = requests.get(source.url, timeout=FeedFetcher.REQUEST_TIMEOUT)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            
            # Try to find items (RSS standard)
            items = []
            for item in root.findall('.//item'):
                guid_el = item.find('guid')
                link_el = item.find('link')
                title_el = item.find('title')
                pubdate_el = item.find('pubDate')
                desc_el = item.find('description')
                
                guid = guid_el.text if guid_el is not None else (link_el.text if link_el is not None else None)
                if not guid:
                    continue
                
                items.append({
                    'guid': guid,
                    'title': title_el.text if title_el is not None else '',
                    'link': link_el.text if link_el is not None else '',
                    'pubdate': pubdate_el.text if pubdate_el is not None else None,
                    'description': desc_el.text if desc_el is not None else ''
                })
            
            logger.info(f"Fetched {len(items)} items from RSS feed: {source.name}")
            return items
        except Exception as e:
            logger.error(f"Error fetching RSS feed {source.url}: {e}")
            return []
    
    @staticmethod
    def fetch_json(source: Source) -> List[Dict]:
        """Fetch and parse JSON feed (custom format)."""
        try:
            resp = requests.get(source.url, timeout=FeedFetcher.REQUEST_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            
            # Expect {'items': [{guid, title, link, pubdate, description}, ...]}
            items = data.get('items', [])
            logger.info(f"Fetched {len(items)} items from JSON feed: {source.name}")
            return items
        except Exception as e:
            logger.error(f"Error fetching JSON feed {source.url}: {e}")
            return []
    
    @staticmethod
    def fetch_feed(source: Source) -> List[Dict]:
        """Route to appropriate parser based on format."""
        if source.format.lower() in ['rss', 'xml']:
            return FeedFetcher.fetch_rss(source)
        elif source.format.lower() == 'json':
            return FeedFetcher.fetch_json(source)
        else:
            logger.warning(f"Unknown feed format: {source.format}")
            return []


def compute_content_hash(title: str, content: str) -> str:
    """Compute SHA256 hash of content for deduplication."""
    combined = (title or '') + '\n' + (content or '')
    return hashlib.sha256(combined.encode()).hexdigest()


def upsert_raw_doc(db: Session, source: Source, item: Dict) -> tuple[bool, Optional[str]]:
    """
    Upsert raw document. Returns (is_new_or_changed, doc_id).
    """
    content_hash = compute_content_hash(item.get('title', ''), item.get('description', ''))
    
    # Check if exists
    existing = db.query(RawDoc).filter(
        RawDoc.source_id == source.id,
        RawDoc.source_guid == item['guid']
    ).first()
    
    if existing:
        # Check if changed
        if existing.content_hash == content_hash:
            logger.debug(f"Document unchanged (hash={content_hash[:8]}): {item.get('title', '')[:50]}")
            return False, str(existing.id)
        else:
            logger.info(f"Document changed: {item.get('title', '')[:50]}")
            existing.content_hash = content_hash
            existing.fetched_at = datetime.utcnow()
            existing.raw_title = item.get('title', '')
            existing.raw_body = item.get('description', '')
            existing.raw_url = item.get('link', '')
            db.commit()
            return True, str(existing.id)
    else:
        # Create new
        new_doc = RawDoc(
            tenant_id=source.tenant_id,
            source_id=source.id,
            source_guid=item['guid'],
            fetched_at=datetime.utcnow(),
            raw_title=item.get('title', ''),
            raw_body=item.get('description', ''),
            raw_url=item.get('link', ''),
            content_hash=content_hash,
            raw_meta={
                'original_pubdate': item.get('pubdate'),
            }
        )
        db.add(new_doc)
        db.commit()
        logger.info(f"Created new raw_doc: {item.get('title', '')[:50]}")
        return True, str(new_doc.id)


def run_ingestion_cycle(db: Session, tenant_id: str):
    """
    Execute one ingestion cycle for a tenant:
    1. Fetch all active sources for tenant.
    2. For each source, fetch feed.
    3. Upsert raw_docs.
    4. Return list of new/changed doc IDs to process.
    """
    logger.info(f"Starting ingestion cycle for tenant: {tenant_id}")
    
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        logger.error(f"Tenant not found: {tenant_id}")
        return []
    
    sources = db.query(Source).filter(
        Source.tenant_id == tenant_id,
        Source.is_active == True
    ).all()
    
    logger.info(f"Found {len(sources)} active sources for tenant")
    
    new_doc_ids = []
    for source in sources:
        logger.info(f"Fetching feed: {source.name} ({source.url})")
        
        items = FeedFetcher.fetch_feed(source)
        for item in items:
            is_new_or_changed, doc_id = upsert_raw_doc(db, source, item)
            if is_new_or_changed:
                new_doc_ids.append(doc_id)
        
        # Update last_fetched
        source.last_fetched = datetime.utcnow()
        db.commit()
    
    logger.info(f"Ingestion cycle complete. New/changed documents: {len(new_doc_ids)}")
    return new_doc_ids
