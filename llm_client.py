"""Azure OpenAI client for LLM operations."""
import json
import logging
import os
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)


class AzureOpenAIClient:
    """Wrapper for Azure OpenAI API calls."""
    
    def __init__(self):
        """Initialize Azure OpenAI client."""
        self.endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_key = os.getenv("AZURE_OPENAI_API_KEY")
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        self.use_mock = not (self.endpoint and self.api_key)
        
        if self.use_mock:
            logger.warning("Azure OpenAI not configured; using mock responses")
        else:
            try:
                from azure.ai.openai import AzureOpenAI
                self.client = AzureOpenAI(
                    api_key=self.api_key,
                    api_version=self.api_version,
                    azure_endpoint=self.endpoint
                )
            except ImportError:
                logger.error("azure-ai-openai package not installed")
                self.use_mock = True
    
    def classify_and_extract(self, raw_text: str) -> Dict:
        """
        Call GPT-4o-mini for classification and extraction.
        Returns JSON with domain, summary, deadlines, severity, etc.
        """
        if self.use_mock:
            return self._mock_classification(raw_text)
        
        try:
            prompt = f"""You are a regulatory classifier. Analyze the following text and return ONLY valid JSON (no commentary).

TEXT:
{raw_text}

Return JSON with exactly these fields:
{{
  "domain": "ai|privacy|cyber|other",
  "normalized_summary": "max 80 words",
  "published_at": "YYYY-MM-DD or null",
  "deadlines": ["YYYY-MM-DD", ...],
  "impacted_assets": ["analytics","model_api","telemetry","cloud_region","payments"],
  "severity": 0-10,
  "suggested_teams": ["Legal","Product","Security"]
}}"""
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a regulatory classifier. Return JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                max_tokens=600,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            result['llm_model'] = 'gpt-4o-mini'
            result['llm_temperature'] = 0.0
            result['prompt_id'] = 'classifier_v1'
            return result
        except Exception as e:
            logger.error(f"Error calling LLM for classification: {e}")
            return self._mock_classification(raw_text)
    
    def generate_embeddings(self, text: str) -> List[float]:
        """Generate embeddings for text using Azure OpenAI embeddings model."""
        if self.use_mock:
            return self._mock_embedding(text)
        
        try:
            response = self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            return self._mock_embedding(text)
    
    def generate_task(self, signal_summary: str, company_profile: Dict, suggested_teams: List[str], deadline: Optional[str]) -> Dict:
        """Generate task JSON using LLM."""
        if self.use_mock:
            return self._mock_task_generation(signal_summary, company_profile, suggested_teams)
        
        try:
            prompt = f"""You are an operational playbook generator. Create a task JSON.

Signal: {signal_summary}
Company: {company_profile.get('name', 'Unknown')} (countries: {', '.join(company_profile.get('countries', []))})
Deadline: {deadline}
Teams: {', '.join(suggested_teams)}

Return JSON:
{{
  "title": "short title",
  "description": "1-2 sentences",
  "suggested_actions": [
    {{"action": "description", "owner": "team", "timeframe_days": 3}}
  ],
  "references": [
    {{"url": "", "text": ""}}
  ]
}}"""
            
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a task generator. Return JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                max_tokens=400,
                response_format={"type": "json_object"}
            )
            
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            logger.error(f"Error generating task: {e}")
            return self._mock_task_generation(signal_summary, company_profile, suggested_teams)
    
    @staticmethod
    def _mock_classification(text: str) -> Dict:
        """Mock classification response for development."""
        return {
            "domain": "ai" if "ai" in text.lower() else "privacy" if "privacy" in text.lower() else "cyber",
            "normalized_summary": text[:100] + "..." if len(text) > 100 else text,
            "published_at": "2024-12-02",
            "deadlines": ["2025-01-15"],
            "impacted_assets": ["analytics", "model_api"],
            "severity": 7,
            "suggested_teams": ["Legal", "Product"],
            "llm_model": "mock",
            "llm_temperature": 0.0,
            "prompt_id": "classifier_v1"
        }
    
    @staticmethod
    def _mock_embedding(text: str) -> List[float]:
        """Mock embedding for development."""
        import hashlib
        import numpy as np
        # Deterministic fake embedding based on text hash
        h = hashlib.md5(text.encode()).hexdigest()
        np.random.seed(int(h[:8], 16) % (2**32 - 1))
        return np.random.randn(1536).tolist()
    
    @staticmethod
    def _mock_task_generation(signal_summary: str, company_profile: Dict, suggested_teams: List[str]) -> Dict:
        """Mock task generation."""
        return {
            "title": f"Review {company_profile.get('name', 'Company')} exposure to regulatory change",
            "description": f"Assess impact of recent {suggested_teams[0]} requirement on {company_profile.get('name', 'Company')}.",
            "suggested_actions": [
                {"action": "Schedule legal review", "owner": "Legal", "timeframe_days": 3},
                {"action": "Assess technical implementation", "owner": "Product", "timeframe_days": 5},
                {"action": "Document compliance approach", "owner": "Compliance", "timeframe_days": 10}
            ],
            "references": []
        }


# Singleton
_llm_client: Optional[AzureOpenAIClient] = None


def get_llm_client() -> AzureOpenAIClient:
    """Get or create LLM client."""
    global _llm_client
    if _llm_client is None:
        _llm_client = AzureOpenAIClient()
    return _llm_client
