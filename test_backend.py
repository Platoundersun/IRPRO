"""Unit tests for ingestion and processing."""
import pytest
from datetime import datetime
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, Tenant, Source, RawDoc, Signal
from app.ingest.feed_fetcher import compute_content_hash, FeedFetcher
from app.processor.llm_client import AzureOpenAIClient
from app.processor.impact_mapper import ImpactMapper


# In-memory SQLite for tests
@pytest.fixture
def db():
    """Create in-memory test database."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def test_content_hash():
    """Test content hash computation."""
    text = "Hello world"
    h1 = compute_content_hash(text, "")
    h2 = compute_content_hash(text, "")
    assert h1 == h2
    assert len(h1) == 64  # SHA256 hex


def test_mock_classification():
    """Test LLM mock classification."""
    llm = AzureOpenAIClient()
    result = llm.classify_and_extract("AI regulation update")
    
    assert 'domain' in result
    assert 'normalized_summary' in result
    assert 'severity' in result
    assert 0 <= result['severity'] <= 10


def test_mock_embedding():
    """Test LLM mock embedding."""
    llm = AzureOpenAIClient()
    vec1 = llm.generate_embeddings("Test text")
    vec2 = llm.generate_embeddings("Test text")
    
    assert len(vec1) == 1536
    assert vec1 == vec2  # Deterministic


def test_impact_score():
    """Test impact scoring."""
    score, reasons = ImpactMapper.compute_score(
        vector_sim=0.8,
        country_match=True,
        product_match=True,
        signal_domain="ai",
        company_uses_ai=True
    )
    
    assert 0 <= score <= 1.0
    assert len(reasons) > 0
    assert score > 0.8  # Should be high


def test_tenant_creation(db):
    """Test tenant creation."""
    tenant = Tenant(name="Test Corp")
    db.add(tenant)
    db.commit()
    
    retrieved = db.query(Tenant).filter(Tenant.name == "Test Corp").first()
    assert retrieved is not None
    assert retrieved.name == "Test Corp"


def test_raw_doc_upsert(db):
    """Test raw document upsert."""
    tenant = Tenant(name="Test Corp")
    db.add(tenant)
    db.commit()
    
    source = Source(
        tenant_id=tenant.id,
        name="Test Feed",
        url="http://example.com/feed",
        country="US",
        domain="ai"
    )
    db.add(source)
    db.commit()
    
    # Insert first doc
    doc1 = RawDoc(
        tenant_id=tenant.id,
        source_id=source.id,
        source_guid="guid1",
        fetched_at=datetime.utcnow(),
        raw_title="Test",
        raw_body="Content",
        content_hash="hash123"
    )
    db.add(doc1)
    db.commit()
    
    # Verify
    count = db.query(RawDoc).filter(RawDoc.source_guid == "guid1").count()
    assert count == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
