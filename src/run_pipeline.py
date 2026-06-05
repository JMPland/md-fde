"""
AI Processing Pipeline - Process client applications with AI

Loads CSV data, processes through AI models for risk assessment and
onboarding summary generation, outputs structured JSON.

Usage:
    uv run python src/run_pipeline.py --csv data.csv
    uv run python src/run_pipeline.py --csv data.csv --output custom_name.json
"""
import sys
import os
# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import json
import logging
from datetime import datetime
from typing import List, Dict
from dotenv import load_dotenv

from src.data.loader import load_client_data
from src.ai.processor import AIProcessor
from src.ai.schemas import ProcessedApplication
from pydantic import ValidationError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def process_applications(csv_path: str) -> List[Dict]:
    """
    Process client applications through AI pipeline.
    
    Args:
        csv_path: Path to CSV file with client applications
        
    Returns:
        List of processed applications with AI-generated assessments
    """
    logger.info("=" * 60)
    logger.info("AI Processing Pipeline")
    logger.info("=" * 60)
    
    # Load applications
    applications = load_client_data(csv_path)
    logger.info(f"Loaded {len(applications)} client applications")
    
    # Initialize AI processor
    ai_processor = AIProcessor()
    
    # Process each application
    processed_results = []
    
    for i, app in enumerate(applications, 1):
        logger.info(f"\n[{i}/{len(applications)}] Processing {app['application_id']}: {app['client_name']}")
        logger.info("-" * 60)
        
        try:
            # Generate risk assessment
            risk_assessment = ai_processor.generate_risk_assessment(app)
            
            # Check if validation failed
            if risk_assessment.get('validation_failed'):
                logger.error(f"⚠️  Schema validation failed - routing to HITL queue")
                logger.error(f"   Error: {risk_assessment['brief_reasoning']}")
                
                # Create minimal onboarding summary for failed validation
                onboarding_summary = {
                    "client_profile": f"Application {app['application_id']} requires manual review - AI schema validation failed",
                    "services_requested": app.get('requested_services', 'See application'),
                    "complexity_assessment": "Unable to assess - schema validation failed during AI processing",
                    "risk_context": "AI processing encountered validation errors. This indicates the AI output did not conform to expected schema.",
                    "next_actions": "ENGINEER REVIEW REQUIRED: 1) Review validation error details in Compliance Queue 2) Debug AI prompt/schema mismatch 3) Manually process application after schema fix"
                }
            else:
                logger.info(f"Risk Level: {risk_assessment['risk_level']} (Confidence: {risk_assessment['confidence']:.2f})")
                if risk_assessment['confidence'] < 0.7:
                    logger.warning(f"⚠️  Low confidence - routes to HITL")
                logger.info(f"Brief Reasoning: {risk_assessment['brief_reasoning']}")
                
                # Generate onboarding summary
                onboarding_summary = ai_processor.generate_onboarding_summary(app, risk_assessment)
            
            # Combine results
            processed_app = {
                "application_id": app["application_id"],
                "client_name": app["client_name"],
                "client_type": app["client_type"],
                "requested_services": app["requested_services"],
                "estimated_aum": app["estimated_aum"],
                "submission_date": app["submission_date"],
                "description": app["description"],
                "risk_level": risk_assessment["risk_level"],
                "confidence": risk_assessment["confidence"],
                "brief_reasoning": risk_assessment["brief_reasoning"],
                "detailed_analysis": risk_assessment["detailed_analysis"],
                "onboarding_summary": onboarding_summary,
                "validation_failed": risk_assessment.get("validation_failed", False)
            }
            
            # Validate through Pydantic schema (contract enforcement at pipeline boundary)
            try:
                validated_app = ProcessedApplication(**processed_app)
                processed_results.append(validated_app.model_dump())
                logger.info("✓ Processing complete (schema validated)")
            except ValidationError as e:
                logger.error(f"❌ ProcessedApplication validation failed: {e.errors()}")
                logger.warning("Adding to results with validation_failed flag")
                # Add anyway with validation flag for HITL routing
                processed_app["validation_failed"] = True
                processed_app["risk_level"] = "Validation Failed"
                processed_app["confidence"] = 0.0  # Validation failures always have 0.0 confidence
                processed_results.append(processed_app)
                logger.info("✓ Added to results (requires HITL review)")
            
        except Exception as e:
            logger.error(f"✗ Error processing {app['application_id']}: {str(e)}")
            continue
    
    logger.info(f"\n{'=' * 60}")
    logger.info(f"AI Processing Complete: {len(processed_results)}/{len(applications)} applications processed")
    logger.info("=" * 60)
    
    return processed_results


def main():
    """Main entry point for AI processing pipeline."""
    # Load environment variables
    load_dotenv()
    
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="AI-Powered Client Intake Processing Pipeline"
    )
    parser.add_argument(
        '--csv',
        default='data/inputs/crestview_client_applications.csv',
        help='Path to CSV file with client applications (default: data/inputs/data.csv)'
    )
    parser.add_argument(
        '--output',
        help='Output JSON file path (default: data/outputs/processed_clients_<timestamp>.json)'
    )
    
    args = parser.parse_args()
    
    try:
        # Process applications
        processed_results = process_applications(args.csv)
        
        if not processed_results:
            logger.error("No applications were successfully processed. Exiting.")
            return
        
        # Determine output path
        if args.output:
            output_path = args.output
        else:
            # Default to data/outputs/ directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"data/outputs/processed_clients_{timestamp}.json"
        
        # Save to JSON
        with open(output_path, 'w') as f:
            json.dump(processed_results, f, indent=2)
        
        logger.info(f"\n✓ Saved results to: {output_path}")
        logger.info(f"✓ Pipeline completed successfully!")
        
    except KeyboardInterrupt:
        logger.info("\n\nProcess interrupted by user")
    except Exception as e:
        logger.error(f"\n✗ Fatal error: {str(e)}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
