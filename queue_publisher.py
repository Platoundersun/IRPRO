"""Azure Service Bus utilities for queue operations."""
import json
import logging
import os
from typing import Dict, Optional

from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.identity import DefaultAzureCredential

logger = logging.getLogger(__name__)


class ServiceBusManager:
    """Manages interactions with Azure Service Bus."""
    
    def __init__(self, connection_string: Optional[str] = None):
        """Initialize Service Bus client."""
        self.connection_string = connection_string or os.getenv("SERVICE_BUS_CONNECTION_STRING")
        if not self.connection_string:
            logger.warning("SERVICE_BUS_CONNECTION_STRING not set; using mock mode")
            self.client = None
        else:
            self.client = ServiceBusClient.from_connection_string(self.connection_string)
    
    def enqueue_processing_job(self, raw_doc_id: str, tenant_id: str) -> bool:
        """Enqueue a raw document for processing."""
        if not self.client:
            logger.warning(f"Mock: would enqueue processing job for raw_doc_id={raw_doc_id}")
            return True
        
        try:
            queue_name = "processing-jobs"
            with self.client:
                sender = self.client.get_queue_sender(queue_name=queue_name)
                message_body = json.dumps({
                    "raw_doc_id": raw_doc_id,
                    "tenant_id": tenant_id,
                    "timestamp": datetime.utcnow().isoformat()
                })
                message = ServiceBusMessage(message_body)
                sender.send_messages(message)
            logger.info(f"Enqueued processing job: {raw_doc_id}")
            return True
        except Exception as e:
            logger.error(f"Error enqueuing processing job: {e}")
            return False
    
    def dequeue_processing_jobs(self, max_messages: int = 10) -> list[Dict]:
        """Dequeue processing jobs from Service Bus."""
        if not self.client:
            logger.warning("Mock: no messages in mock mode")
            return []
        
        messages = []
        try:
            queue_name = "processing-jobs"
            with self.client:
                receiver = self.client.get_queue_receiver(queue_name=queue_name, max_wait_time=5)
                for msg in receiver:
                    try:
                        data = json.loads(str(msg))
                        messages.append(data)
                        receiver.complete_message(msg)
                        if len(messages) >= max_messages:
                            break
                    except Exception as e:
                        logger.error(f"Error processing message: {e}")
                        receiver.abandon_message(msg)
        except Exception as e:
            logger.error(f"Error dequeuing: {e}")
        
        return messages


# Singleton instance
_sb_manager: Optional[ServiceBusManager] = None


def get_service_bus_manager() -> ServiceBusManager:
    """Get or create Service Bus manager."""
    global _sb_manager
    if _sb_manager is None:
        _sb_manager = ServiceBusManager()
    return _sb_manager


from datetime import datetime
