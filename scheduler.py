"""Ingestion scheduler — periodically fetches feeds and enqueues for processing."""
import logging
import time
from typing import Optional

from app.db.db import SessionLocal
from app.db.models import Tenant
from app.ingest.feed_fetcher import run_ingestion_cycle
from app.ingest.queue_publisher import get_service_bus_manager

logger = logging.getLogger(__name__)


def run_ingestion_for_tenant(tenant_id: str) -> int:
    """
    Run one full ingestion cycle for a tenant.
    
    Returns count of new/changed documents found.
    """
    db = SessionLocal()
    try:
        logger.info(f"Running ingestion for tenant {tenant_id}")
        
        # Fetch and upsert raw docs
        new_doc_ids = run_ingestion_cycle(db, tenant_id)
        
        # Enqueue for processing
        sb = get_service_bus_manager()
        enqueued = 0
        for doc_id in new_doc_ids:
            if sb.enqueue_processing_job(doc_id, tenant_id):
                enqueued += 1
        
        logger.info(f"Ingestion complete: {len(new_doc_ids)} new/changed docs, {enqueued} enqueued")
        return len(new_doc_ids)
    finally:
        db.close()


def run_ingestion_for_all_tenants() -> int:
    """
    Run ingestion for all active tenants.
    
    Returns total count of documents found.
    """
    db = SessionLocal()
    try:
        tenants = db.query(Tenant).all()
        logger.info(f"Running ingestion for {len(tenants)} tenants")
        
        total = 0
        for tenant in tenants:
            count = run_ingestion_for_tenant(str(tenant.id))
            total += count
        
        logger.info(f"Ingestion cycle complete: {total} total documents")
        return total
    finally:
        db.close()


def run_ingestion_loop(check_interval: int = 3600, run_all_tenants: bool = True):
    """
    Run continuous ingestion loop.
    
    Args:
        check_interval: seconds between ingestion cycles (default 1 hour)
        run_all_tenants: if True, ingest all tenants; else just first tenant (dev mode)
    """
    logger.info(f"Starting ingestion loop (interval={check_interval}s)")
    
    while True:
        try:
            if run_all_tenants:
                run_ingestion_for_all_tenants()
            else:
                db = SessionLocal()
                try:
                    tenant = db.query(Tenant).first()
                    if tenant:
                        run_ingestion_for_tenant(str(tenant.id))
                finally:
                    db.close()
            
            logger.debug(f"Next ingestion in {check_interval}s")
            time.sleep(check_interval)
        except KeyboardInterrupt:
            logger.info("Ingestion loop interrupted")
            break
        except Exception as e:
            logger.error(f"Error in ingestion loop: {e}", exc_info=True)
            time.sleep(check_interval)
