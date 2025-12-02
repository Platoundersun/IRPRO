"""Impact mapping and task generation logic."""
import json
import logging
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session
from app.db.db import SessionLocal
from app.db.models import Signal, Company, CompanyVector, Task, SignalVector, User
from app.processor.llm_client import get_llm_client

logger = logging.getLogger(__name__)

# Thresholds for task creation
VECTOR_SIMILARITY_WEIGHT = 0.6
COUNTRY_MATCH_BOOST = 0.25
PRODUCT_MATCH_BOOST = 0.15
TASK_CREATION_THRESHOLD = 0.60  # Min score to create task


class ImpactMapper:
    """Maps signals to company exposures using hybrid (vector + deterministic) approach."""
    
    @staticmethod
    def compute_score(
        vector_sim: float,
        country_match: bool,
        product_match: bool,
        signal_domain: str,
        company_uses_ai: bool
    ) -> Tuple[float, List[str]]:
        """
        Compute exposure score (0..1) with reasoning.
        
        Args:
            vector_sim: cosine similarity (0..1)
            country_match: signal country in company countries
            product_match: signal impacted assets intersect company products
            signal_domain: ai|privacy|cyber|other
            company_uses_ai: if company uses AI, boost AI signals
        
        Returns:
            (score, reasons)
        """
        score = VECTOR_SIMILARITY_WEIGHT * vector_sim
        reasons = [f"Vector similarity: {vector_sim:.2f}"]
        
        if country_match:
            score += COUNTRY_MATCH_BOOST
            reasons.append("Geographic match (country in company profile)")
        
        if product_match:
            score += PRODUCT_MATCH_BOOST
            reasons.append("Product/asset overlap with company")
        
        if signal_domain == "ai" and company_uses_ai:
            score += 0.1
            reasons.append("Company uses AI (domain boost)")
        
        return min(score, 1.0), reasons
    
    @staticmethod
    def find_company_exposures(
        db: Session,
        signal: Signal,
        vector_sim_threshold: float = 0.3
    ) -> List[Tuple[Company, float, List[str]]]:
        """
        Find all companies exposed to a signal.
        
        Returns list of (company, score, reasons).
        """
        exposures = []
        
        # Get signal vector
        sig_vec = db.query(SignalVector).filter(SignalVector.signal_id == signal.id).first()
        if not sig_vec:
            logger.warning(f"No vector for signal {signal.id}")
            return exposures
        
        # Find nearest companies by vector similarity
        companies = db.query(Company).filter(Company.tenant_id == signal.tenant_id).all()
        
        for company in companies:
            co_vec = db.query(CompanyVector).filter(CompanyVector.company_id == company.id).first()
            
            # Compute vector similarity (use 1 - distance for cosine)
            if co_vec:
                # pgvector <#> is cosine distance; convert to similarity
                vector_sim = max(0, 1 - (sig_vec.embedding.distance_to(co_vec.embedding) if hasattr(sig_vec.embedding, 'distance_to') else 0.5))
            else:
                vector_sim = 0.3  # Default if no vector
            
            # Deterministic boosts
            country_match = signal.country in (company.countries or [])
            product_match = bool(set(signal.llm_metadata.get('impacted_assets', [])) & set(company.products or []))
            
            # Compute score
            score, reasons = ImpactMapper.compute_score(
                vector_sim,
                country_match,
                product_match,
                signal.domain or 'other',
                company.uses_ai or False
            )
            
            if score >= vector_sim_threshold:
                exposures.append((company, score, reasons))
        
        # Sort by score
        exposures.sort(key=lambda x: x[1], reverse=True)
        return exposures


def generate_tasks_for_signal(db: Session, signal: Signal, user_id: Optional[UUID] = None) -> int:
    """
    Generate tasks for a signal based on impacted companies.
    
    Returns count of tasks created.
    """
    logger.info(f"Generating tasks for signal {signal.id}")
    
    exposures = ImpactMapper.find_company_exposures(db, signal, vector_sim_threshold=TASK_CREATION_THRESHOLD)
    logger.info(f"Found {len(exposures)} companies above threshold")
    
    llm = get_llm_client()
    task_count = 0
    
    for company, score, reasons in exposures:
        try:
            # Generate task using LLM
            task_data = llm.generate_task(
                signal_summary=signal.normalized_summary or '',
                company_profile={
                    'name': company.name,
                    'countries': company.countries or [],
                    'products': company.products or []
                },
                suggested_teams=signal.llm_metadata.get('suggested_teams', ['Legal']),
                deadline=signal.deadline
            )
            
            # Create task
            task = Task(
                tenant_id=signal.tenant_id,
                company_id=company.id,
                signal_id=signal.id,
                title=task_data.get('title', f"Review exposure: {company.name}"),
                description=task_data.get('description', signal.normalized_summary),
                suggested_actions=task_data.get('suggested_actions', []),
                assigned_to={
                    'teams': signal.llm_metadata.get('suggested_teams', []),
                    'users': []
                },
                due_date=signal.deadline,
                severity=signal.severity,
                created_by=user_id
            )
            db.add(task)
            db.commit()
            
            logger.info(f"Created task for company {company.name} (score={score:.2f})")
            task_count += 1
        except Exception as e:
            logger.error(f"Error generating task for {company.name}: {e}")
            db.rollback()
    
    return task_count


def create_or_update_company_vector(db: Session, company: Company):
    """Create or update company vector from profile."""
    llm = get_llm_client()
    
    # Build profile text for embedding
    profile_text = f"""
    Company: {company.name}
    Countries: {', '.join(company.countries or [])}
    Products: {', '.join(company.products or [])}
    Uses AI: {company.uses_ai}
    Processes Personal Data: {company.processes_personal_data}
    Cross-border Transfers: {company.cross_border_transfers}
    {company.profile_text or ''}
    """.strip()
    
    embedding = llm.generate_embeddings(profile_text)
    
    # Check if vector exists
    existing = db.query(CompanyVector).filter(CompanyVector.company_id == company.id).first()
    if existing:
        existing.embedding = embedding
    else:
        cv = CompanyVector(company_id=company.id, embedding=embedding)
        db.add(cv)
    
    db.commit()
    logger.info(f"Created/updated vector for company {company.name}")
