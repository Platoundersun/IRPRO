"""Entry point for processing worker."""
import logging
import sys

from app.core.config import get_settings
from app.db.db import apply_migrations
from app.processor.worker import run_worker_loop

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    settings = get_settings()
    logger.info(f"Starting processing worker (env={settings.ENV})")
    
    # Apply migrations
    try:
        logger.info("Applying database migrations...")
        apply_migrations()
        logger.info("Migrations complete")
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        sys.exit(1)
    
    # Run worker loop (default: check queue every 30s)
    check_interval = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    max_messages = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    run_worker_loop(check_interval=check_interval, max_messages_per_cycle=max_messages)
