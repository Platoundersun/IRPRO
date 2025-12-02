"""Core configuration and FastAPI app setup."""
import logging
import os
from typing import Optional

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class Settings:
    """Application settings from environment."""
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/irpro")
    
    # Azure OpenAI
    AZURE_OPENAI_ENDPOINT: Optional[str] = os.getenv("AZURE_OPENAI_ENDPOINT")
    AZURE_OPENAI_API_KEY: Optional[str] = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
    
    # Service Bus
    SERVICE_BUS_CONNECTION_STRING: Optional[str] = os.getenv("SERVICE_BUS_CONNECTION_STRING")
    
    # App settings
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    ENV: str = os.getenv("ENV", "development")
    
    # Feature flags
    ENABLE_VECTOR_SEARCH: bool = True
    ENABLE_RAG_CHAT: bool = True


settings = Settings()


def get_settings() -> Settings:
    """Get application settings."""
    return settings
