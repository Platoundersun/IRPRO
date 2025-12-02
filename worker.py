"""Processing worker — consumes queue, classifies signals, generates embeddings, maps impact."""
import json
import logging
import time
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session
from app.db.db import SessionLocal, set_tenant_context
from app.db.models import RawDoc, Signal, SignalVector, SignalHistory
from app.processor.llm_client import get_llm_client
from app.processor.impact_mapper import generate_tasks_for_signal
from app.ingest.queue_publisher import get_service_bus_manager

logger = logging.getLogger(__name__)


def process_raw_document(db: Session, raw_doc_id: str, tenant_id: str) -> bool:
    """
    Process a single raw document:
    1. Load raw_doc
    2. Normalize and classify using LLM
    3. Generate embedding
    4. Create signal and signal_vector
    5. Generate tasks via impact mapping
    6. Store audit trail
    
    Returns success boolean.
    """
    try:
        # Set tenant context for RLS
        set_tenant_context(db, tenant_id)
        
        # Load raw document
        raw_doc = db.query(RawDoc).filter(
            RawDoc.id == raw_doc_id,
            RawDoc.tenant_id == tenant_id
        ).first()
        
        if not raw_doc:
            logger.error(f"Raw document not found: {raw_doc_id}")
            return False
        
        logger.info(f"Processing raw_doc {raw_doc_id[:8]}: {raw_doc.raw_title[:50]}")
        
        # Normalize text
        text_to_classify = (raw_doc.raw_title or '') + '\n' + (raw_doc.raw_body or '')
        
        # Call LLM for classification
        llm = get_llm_client()
        classification = llm.classify_and_extract(text_to_classify)
        
        logger.info(f"Classified as: domain={classification['domain']}, severity={classification['severity']}")
        
        # Check if signal already exists for this raw_doc
        existing_signal = db.query(Signal).filter(
            Signal.raw_doc_id == raw_doc_id,
            Signal.tenant_id == tenant_id
        ).first()
        
        if existing_signal:
            logger.info(f"Signal already exists for raw_doc, updating...")
            # Store diff in history
            db.add(SignalHistory(
                signal_id=existing_signal.id,
                change_summary="Re-processed signal",
                raw_snapshot=classification
            ))
            
            # Update signal
            existing_signal.normalized_title = classification.get('normalized_summary', '')[:100]
            existing_signal.normalized_summary = classification.get('normalized_summary', '')
            existing_signal.domain = classification.get('domain', 'other')
            existing_signal.severity = classification.get('severity', 0)
            existing_signal.deadline = classification.get('deadlines', [None])[0] if classification.get('deadlines') else None
            existing_signal.llm_metadata = classification
            db.commit()
            signal = existing_signal
        else:
            # Create new signal
            signal = Signal(
                tenant_id=UUID(tenant_id),
                raw_doc_id=UUID(raw_doc_id),
                normalized_title=classification.get('normalized_summary', '')[:100],
                normalized_summary=classification.get('normalized_summary', ''),
                country=raw_doc.raw_meta.get('source_country') or 'US',
                domain=classification.get('domain', 'other'),
                published_at=datetime.fromisoformat(raw_doc.raw_meta.get('original_pubdate')) if raw_doc.raw_meta.get('original_pubdate') else datetime.utcnow(),
                severity=classification.get('severity', 0),
                deadline=classification.get('deadlines', [None])[0] if classification.get('deadlines') else None,
                llm_metadata=classification
            )
            db.add(signal)
            db.commit()
            logger.info(f"Created signal {signal.id}")
        
        # Generate embedding for signal
        text_to_embed = signal.normalized_summary or signal.normalized_title or ''
        embedding = llm.generate_embeddings(text_to_embed)
        
        # Store or update signal vector
        existing_vec = db.query(SignalVector).filter(SignalVector.signal_id == signal.id).first()
        if existing_vec:
            existing_vec.embedding = embedding
        else:
            sig_vec = SignalVector(signal_id=signal.id, embedding=embedding)
            db.add(sig_vec)
        db.commit()
        logger.info(f"Stored embedding for signal {signal.id}")
        
        # Generate tasks via impact mapping
        task_count = generate_tasks_for_signal(db, signal)
        logger.info(f"Generated {task_count} tasks")
        
        return True
    except Exception as e:
        logger.error(f"Error processing raw_doc {raw_doc_id}: {e}", exc_info=True)
        db.rollback()
        return False


def process_queue_batch(max_messages: int = 10) -> int:
    """
    Dequeue and process a batch of messages.
    
    Returns count of successfully processed messages.
    """
    sb = get_service_bus_manager()
    messages = sb.dequeue_processing_jobs(max_messages=max_messages)
    
    logger.info(f"Processing {len(messages)} messages from queue")
    
    processed = 0
    for msg in messages:
        db = SessionLocal()
        try:
            raw_doc_id = msg.get('raw_doc_id')
            tenant_id = msg.get('tenant_id')
            
            if not raw_doc_id or not tenant_id:
                logger.error(f"Invalid message: {msg}")
                continue
            
            success = process_raw_document(db, raw_doc_id, tenant_id)
            if success:
                processed += 1
        finally:
            db.close()
    
    return processed


def run_worker_loop(check_interval: int = 30, max_messages_per_cycle: int = 10):
    """
    Run continuous worker loop.
    
    Args:
        check_interval: seconds between queue checks
        max_messages_per_cycle: max messages to process per check
    """
    logger.info(f"Starting processing worker loop (check_interval={check_interval}s)")
    
    while True:
        try:
            processed = process_queue_batch(max_messages=max_messages_per_cycle)
            if processed > 0:
                logger.info(f"Processed {processed} messages")
            else:
                logger.debug("No messages to process")
            
            time.sleep(check_interval)
        except KeyboardInterrupt:
            logger.info("Worker interrupted")
            break
        except Exception as e:
            logger.error(f"Error in worker loop: {e}", exc_info=True)
            time.sleep(check_interval)
