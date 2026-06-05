"""
Pydantic schemas for AI pipeline output validation with defensive parsing.

All schemas use .safe_parse() to never raise errors - invalid data sets
validation_failed=True and routes to human review.
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class ComplianceFlag(BaseModel):
    """
    Structured compliance flag with defensive parsing.
    validation_failed=True if parsing fails.
    """
    status: Literal["Clear", "Flag", "Unknown"] = "Unknown"
    reasoning: str = "Validation failed"
    validation_failed: bool = False
    
    @classmethod
    def safe_parse(cls, data: dict) -> 'ComplianceFlag':
        """Parse defensively - never raises errors."""
        if not isinstance(data, dict):
            return cls(
                status="Unknown",
                reasoning=f"Invalid data type: {type(data).__name__}",
                validation_failed=True
            )
        
        try:
            # Attempt normal validation
            return cls(
                status=data.get('status', 'Unknown'),
                reasoning=data.get('reasoning', 'No reasoning provided'),
                validation_failed=False
            )
        except Exception as e:
            return cls(
                status="Unknown",
                reasoning=f"Parse failed: {str(e)[:100]}",
                validation_failed=True
            )


class DetailedAnalysis(BaseModel):
    """
    Eight-point compliance analysis with defensive parsing.
    validation_failed=True if ANY ComplianceFlag fails.
    """
    identity_verification: ComplianceFlag
    source_of_funds: ComplianceFlag
    beneficial_ownership: ComplianceFlag
    pep_status: ComplianceFlag
    jurisdiction_risk: ComplianceFlag
    documentation_gaps: ComplianceFlag
    behavioral_flags: ComplianceFlag
    recommended_actions: str = "Validation failed"
    validation_failed: bool = False
    
    @classmethod
    def safe_parse(cls, data: dict) -> 'DetailedAnalysis':
        """Parse defensively with cascading validation."""
        if not isinstance(data, dict):
            # Create all failed flags
            failed_flag = ComplianceFlag(status="Unknown", reasoning="DetailedAnalysis parse failed", validation_failed=True)
            return cls(
                identity_verification=failed_flag,
                source_of_funds=failed_flag,
                beneficial_ownership=failed_flag,
                pep_status=failed_flag,
                jurisdiction_risk=failed_flag,
                documentation_gaps=failed_flag,
                behavioral_flags=failed_flag,
                recommended_actions="Parse failed - invalid data type",
                validation_failed=True
            )
        
        # Parse each ComplianceFlag defensively
        identity = ComplianceFlag.safe_parse(data.get('identity_verification', {}))
        sof = ComplianceFlag.safe_parse(data.get('source_of_funds', {}))
        ownership = ComplianceFlag.safe_parse(data.get('beneficial_ownership', {}))
        pep = ComplianceFlag.safe_parse(data.get('pep_status', {}))
        jurisdiction = ComplianceFlag.safe_parse(data.get('jurisdiction_risk', {}))
        docs = ComplianceFlag.safe_parse(data.get('documentation_gaps', {}))
        behavior = ComplianceFlag.safe_parse(data.get('behavioral_flags', {}))
        
        # Check if any child failed
        any_failed = any([
            identity.validation_failed,
            sof.validation_failed,
            ownership.validation_failed,
            pep.validation_failed,
            jurisdiction.validation_failed,
            docs.validation_failed,
            behavior.validation_failed
        ])
        
        return cls(
            identity_verification=identity,
            source_of_funds=sof,
            beneficial_ownership=ownership,
            pep_status=pep,
            jurisdiction_risk=jurisdiction,
            documentation_gaps=docs,
            behavioral_flags=behavior,
            recommended_actions=data.get('recommended_actions', 'No actions provided'),
            validation_failed=any_failed
        )


class RiskAssessment(BaseModel):
    """
    Risk assessment with confidence scoring and defensive parsing.
    validation_failed=True if DetailedAnalysis fails or own validation fails.
    """
    risk_level: Literal["High", "Medium", "Low", "Validation Failed"] = "Validation Failed"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    brief_reasoning: str = "Validation failed"
    detailed_analysis: DetailedAnalysis
    validation_failed: bool = False
    
    @classmethod
    def safe_parse(cls, data: dict) -> 'RiskAssessment':
        """Parse defensively with cascading validation."""
        if not isinstance(data, dict):
            return cls(
                risk_level="Validation Failed",
                confidence=0.0,
                brief_reasoning="RiskAssessment parse failed - invalid data type",
                detailed_analysis=DetailedAnalysis.safe_parse({}),
                validation_failed=True
            )
        
        # Parse nested DetailedAnalysis
        detailed = DetailedAnalysis.safe_parse(data.get('detailed_analysis', {}))
        
        # Extract fields with defaults
        risk_level = data.get('risk_level', 'Validation Failed')
        if risk_level not in ["High", "Medium", "Low", "Validation Failed"]:
            risk_level = "Validation Failed"
        
        confidence = data.get('confidence', 0.0)
        try:
            confidence = float(confidence)
            if not (0.0 <= confidence <= 1.0):
                confidence = 0.0
        except (ValueError, TypeError):
            confidence = 0.0
        
        brief_reasoning = data.get('brief_reasoning', 'No reasoning provided')
        
        # Determine if validation failed (cascade from detailed_analysis)
        validation_failed = detailed.validation_failed or risk_level == "Validation Failed" or confidence == 0.0
        
        return cls(
            risk_level=risk_level,
            confidence=confidence,
            brief_reasoning=brief_reasoning,
            detailed_analysis=detailed,
            validation_failed=validation_failed
        )
    
    @property
    def requires_human_review(self) -> bool:
        """Check if HITL required based on confidence or validation failure."""
        return self.confidence < 0.7 or self.validation_failed


class OnboardingSummary(BaseModel):
    """Schema for onboarding summary with defensive parsing."""
    client_profile: str = "Validation failed"
    services_requested: str = "Validation failed"
    complexity_assessment: str = "Validation failed"
    risk_context: str = "Validation failed"
    next_actions: str = "Validation failed"
    validation_failed: bool = False
    
    @classmethod
    def safe_parse(cls, data: dict) -> 'OnboardingSummary':
        """Parse defensively - never raises errors."""
        if not isinstance(data, dict):
            return cls(
                client_profile="OnboardingSummary parse failed",
                services_requested="Parse failed",
                complexity_assessment="Parse failed",
                risk_context="Parse failed",
                next_actions="Parse failed",
                validation_failed=True
            )
        
        # Extract with defaults
        client_profile = data.get('client_profile', 'No profile provided')
        services = data.get('services_requested', 'No services listed')
        complexity = data.get('complexity_assessment', 'No assessment')
        risk = data.get('risk_context', 'No risk context')
        actions = data.get('next_actions', 'No actions listed')
        
        # Check if any field is too short (indicates failed generation)
        validation_failed = any(len(str(field)) < 10 for field in [client_profile, services, complexity, risk, actions])
        
        return cls(
            client_profile=client_profile,
            services_requested=services,
            complexity_assessment=complexity,
            risk_context=risk,
            next_actions=actions,
            validation_failed=validation_failed
        )


class ProcessedApplication(BaseModel):
    """
    Complete processed application with cascading validation.
    
    validation_failed=True if ANY nested model fails validation.
    This routes the entire application to human review.
    """
    # Core fields (required)
    application_id: str
    client_name: str
    client_type: str
    
    # Optional fields
    requested_services: Optional[str] = None
    estimated_aum: int = 0
    submission_date: Optional[str] = None
    description: Optional[str] = None
    
    # Risk assessment (typed nested model)
    risk_level: Literal["High", "Medium", "Low", "Validation Failed"] = "Validation Failed"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    brief_reasoning: str = "Validation failed"
    detailed_analysis: DetailedAnalysis
    onboarding_summary: OnboardingSummary
    
    # Validation flag (aggregates all nested failures)
    validation_failed: bool = False
    
    @classmethod
    def safe_parse(cls, data: dict) -> 'ProcessedApplication':
        """
        Parse application defensively with full validation cascade.
        
        Returns ProcessedApplication with validation_failed=True if:
        - Any required field is missing
        - Any nested model (RiskAssessment/OnboardingSummary/DetailedAnalysis/ComplianceFlag) fails
        - confidence == 0.0 (AI couldn't assess)
        """
        if not isinstance(data, dict):
            return cls(
                application_id="UNKNOWN",
                client_name="Parse Failed",
                client_type="Unknown",
                risk_level="Validation Failed",
                confidence=0.0,
                brief_reasoning="ProcessedApplication parse failed - invalid data type",
                detailed_analysis=DetailedAnalysis.safe_parse({}),
                onboarding_summary=OnboardingSummary.safe_parse({}),
                validation_failed=True
            )
        
        # Extract core fields
        app_id = data.get('application_id', 'UNKNOWN')
        client_name = data.get('client_name', 'Unknown Client')
        client_type = data.get('client_type', 'Unknown')
        
        # Parse nested models
        # Note: data might have old structure with separate risk/detailed fields
        # or new structure with nested risk_assessment
        if 'detailed_analysis' in data and 'risk_level' in data:
            # Old structure: detailed_analysis and risk fields at top level
            risk_data = {
                'risk_level': data.get('risk_level', 'Validation Failed'),
                'confidence': data.get('confidence', 0.0),
                'brief_reasoning': data.get('brief_reasoning', 'No reasoning'),
                'detailed_analysis': data.get('detailed_analysis', {})
            }
            risk_assessment = RiskAssessment.safe_parse(risk_data)
        else:
            # New structure: nested risk_assessment object
            risk_assessment = RiskAssessment.safe_parse(data.get('risk_assessment', {}))
        
        onboarding = OnboardingSummary.safe_parse(data.get('onboarding_summary', {}))
        
        # Aggregate validation failures
        # Check if validation_failed was explicitly set in input (manual override)
        explicit_validation_failed = data.get('validation_failed')
        if explicit_validation_failed is True:
            # Respect manual override - someone explicitly flagged this as validation failed
            validation_failed = True
        else:
            # Calculate from nested models
            validation_failed = (
                risk_assessment.validation_failed or
                onboarding.validation_failed or
                app_id == "UNKNOWN" or
                client_name == "Unknown Client"
            )
        
        # Force HITL routing if validation failed
        if validation_failed:
            risk_level = "Validation Failed"
            confidence = 0.0
        else:
            risk_level = risk_assessment.risk_level
            confidence = risk_assessment.confidence
        
        return cls(
            application_id=app_id,
            client_name=client_name,
            client_type=client_type,
            requested_services=data.get('requested_services'),
            estimated_aum=data.get('estimated_aum', 0),
            submission_date=data.get('submission_date'),
            description=data.get('description'),
            risk_level=risk_level,
            confidence=confidence,
            brief_reasoning=risk_assessment.brief_reasoning,
            detailed_analysis=risk_assessment.detailed_analysis,
            onboarding_summary=onboarding,
            validation_failed=validation_failed
        )
    
    @property
    def requires_human_review(self) -> bool:
        """Check if application should route to HITL."""
        return self.confidence < 0.7 or self.validation_failed
