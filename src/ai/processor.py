"""
AI processor module for generating risk assessments and onboarding summaries
using OpenAI's API with Pydantic schema validation.
"""
import os
import json
import logging
from typing import Dict, Optional
from pathlib import Path
from openai import OpenAI
import time
from pydantic import ValidationError

from .schemas import RiskAssessment, OnboardingSummary

logger = logging.getLogger(__name__)


class AIProcessor:
    """Handles AI processing for client applications using OpenAI."""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o"):
        """
        Initialize the AI processor.
        
        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env variable)
            model: OpenAI model to use (default: gpt-4o)
        """
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        if not self.api_key:
            raise ValueError("OpenAI API key not provided. Set OPENAI_API_KEY environment variable.")
        
        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.prompts_dir = Path(__file__).parent.parent.parent / 'prompts'
        logger.info(f"Initialized AIProcessor with model: {self.model}")
    
    def _load_prompt(self, filename: str) -> str:
        """Load prompt template from file."""
        prompt_path = self.prompts_dir / filename
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def generate_risk_assessment(self, application: Dict, retry_count: int = 3) -> Dict:
        """
        Generate a compliance risk assessment for a client application with schema validation.
        
        Args:
            application: Dictionary containing client application data
            retry_count: Number of retries on API failure
            
        Returns:
            Dictionary with risk_level, confidence, brief_reasoning, and detailed_analysis
            
        Raises:
            ValidationError: If AI output fails Pydantic schema validation (routes to HITL)
        """
        prompt = self._create_risk_assessment_prompt(application)
        
        for attempt in range(retry_count):
            try:
                logger.info(f"Generating risk assessment for {application['application_id']}")
                
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": self._load_prompt('risk_assessment_system.txt')
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.3  # Lower temperature for more consistent compliance analysis
                )
                
                raw_result = json.loads(response.choices[0].message.content)
                
                # Validate through Pydantic schema (hard contract enforcement)
                try:
                    validated = RiskAssessment(**raw_result)
                    
                    # Check if confidence triggers HITL gate
                    if validated.requires_human_review:
                        logger.warning(
                            f"⚠️  Low confidence ({validated.confidence:.2f}) - "
                            f"routes to human review (HITL gate)"
                        )
                    
                    # Convert back to dict for downstream compatibility
                    result = {
                        "risk_level": validated.risk_level,
                        "confidence": validated.confidence,
                        "brief_reasoning": validated.brief_reasoning,
                        "detailed_analysis": validated.detailed_analysis.model_dump()
                    }
                    
                    logger.info(
                        f"Risk assessment complete: {result['risk_level']} risk "
                        f"(confidence: {result['confidence']:.2f})"
                    )
                    return result
                    
                except ValidationError as e:
                    logger.error(f"❌ Schema validation failed - routing to HITL:")
                    logger.error(f"   Validation errors: {e.errors()}")
                    logger.error(f"   Raw output: {raw_result}")
                    
                    # Return validation failure result for HITL routing
                    return {
                        "validation_failed": True,
                        "error_type": "schema_validation",
                        "error_details": e.errors(),
                        "raw_output": raw_result,
                        "risk_level": "Validation Failed",
                        "confidence": 0.0,
                        "brief_reasoning": f"AI output failed schema validation. Requires engineer review.",
                        "detailed_analysis": {
                            "identity_verification": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "source_of_funds": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "beneficial_ownership": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "pep_status": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "jurisdiction_risk": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "documentation_gaps": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "behavioral_flags": {"status": "Unknown", "reasoning": "Schema validation failed"},
                            "recommended_actions": f"ENGINEER REVIEW REQUIRED - Schema validation errors: {len(e.errors())} issue(s). Validation details: {str(e.errors())[:200]}. Raw AI output: {json.dumps(raw_result, indent=2)[:500]}"
                        }
                    }
                
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{retry_count} failed: {str(e)}")
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to generate risk assessment after {retry_count} attempts")
                    raise
    
    def generate_onboarding_summary(self, application: Dict, risk_assessment: Dict, 
                                   retry_count: int = 3) -> Dict:
        """
        Generate an onboarding summary for operations team.
        
        Args:
            application: Dictionary containing client application data
            risk_assessment: Risk assessment results to incorporate
            retry_count: Number of retries on API failure
            
        Returns:
            Dictionary containing structured onboarding summary
        """
        prompt = self._create_onboarding_summary_prompt(application, risk_assessment)
        
        for attempt in range(retry_count):
            try:
                logger.info(f"Generating onboarding summary for {application['application_id']}")
                
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": self._load_prompt('onboarding_system.txt')
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.5
                )
                
                summary = json.loads(response.choices[0].message.content)
                
                # Validate through Pydantic schema (hard contract enforcement)
                try:
                    validated = OnboardingSummary(**summary)
                    logger.info("Onboarding summary generated successfully")
                    return validated.model_dump()
                except ValidationError as e:
                    logger.error(f"❌ Onboarding summary validation failed: {e.errors()}")
                    raise ValueError(f"Onboarding summary validation failed: {e.errors()}")
                
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{retry_count} failed: {str(e)}")
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)
                else:
                    logger.error(f"Failed to generate onboarding summary after {retry_count} attempts")
                    raise
    
    def _create_risk_assessment_prompt(self, application: Dict) -> str:
        """Create the prompt for risk assessment."""
        template = self._load_prompt('risk_assessment_user.txt')
        return template.format(**application)
    
    def _create_onboarding_summary_prompt(self, application: Dict, 
                                         risk_assessment: Dict) -> str:
        """Create the prompt for onboarding summary."""
        template = self._load_prompt('onboarding_user.txt')
        prompt_data = {
            **application,
            'risk_level': risk_assessment['risk_level'],
            'brief_reasoning': risk_assessment['brief_reasoning']
        }
        return template.format(**prompt_data)
