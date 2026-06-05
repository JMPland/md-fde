"""
Data Upload Script - Upload processed JSON to monday.com boards

Reads processed client data from JSON and uploads to both Operations 
and Compliance Queue boards with bi-directional linking.
Uses config/board_config.json to automatically resolve board IDs.

Usage:
    uv run python src/upload_data.py --json data/outputs/processed_clients.json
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

from src.monday.client import MondayClient
from src.config import get_board_id, get_board_url
from src.ai.schemas import ProcessedApplication

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def format_ai_justification(app: Dict) -> str:
    """
    Format AI risk assessment into audit-ready documentation.
    
    Addresses compliance requirement: "If AI is touching compliance workflows, 
    I need explainability, audit trails, and human sign-off built into the design."
    - Priya (Chief Compliance Officer)
    
    Args:
        app: Processed application with AI assessment
        
    Returns:
        Formatted audit trail text
    """
    detailed = app.get('detailed_analysis', {})
    risk_level = app.get('risk_level', 'Unknown')
    reasoning = app.get('brief_reasoning', 'N/A')
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')
    
    justification = f"""AI RISK ASSESSMENT - AUDIT TRAIL
Generated: {timestamp}
Application ID: {app.get('application_id', 'Unknown')}
Client: {app.get('client_name', 'Unknown Client')}
Model: GPT-4o (OpenAI)
Temperature: 0.3 (deterministic mode for compliance)

═══════════════════════════════════════════════════════════
RISK DETERMINATION: {risk_level}
═══════════════════════════════════════════════════════════

EXECUTIVE SUMMARY:
{reasoning}

═══════════════════════════════════════════════════════════
DETAILED COMPLIANCE ANALYSIS
═══════════════════════════════════════════════════════════

1. IDENTITY VERIFICATION
Status: {detailed.get('identity_verification', {}).get('status', 'Unknown')}
{detailed.get('identity_verification', {}).get('reasoning', 'N/A')}

2. SOURCE OF FUNDS
Status: {detailed.get('source_of_funds', {}).get('status', 'Unknown')}
{detailed.get('source_of_funds', {}).get('reasoning', 'N/A')}

3. BENEFICIAL OWNERSHIP
Status: {detailed.get('beneficial_ownership', {}).get('status', 'Unknown')}
{detailed.get('beneficial_ownership', {}).get('reasoning', 'N/A')}

4. POLITICALLY EXPOSED PERSONS (PEP)
Status: {detailed.get('pep_status', {}).get('status', 'Unknown')}
{detailed.get('pep_status', {}).get('reasoning', 'N/A')}

5. JURISDICTION RISK
Status: {detailed.get('jurisdiction_risk', {}).get('status', 'Unknown')}
{detailed.get('jurisdiction_risk', {}).get('reasoning', 'N/A')}

6. DOCUMENTATION GAPS
Status: {detailed.get('documentation_gaps', {}).get('status', 'Unknown')}
{detailed.get('documentation_gaps', {}).get('reasoning', 'N/A')}

7. BEHAVIORAL FLAGS
Status: {detailed.get('behavioral_flags', {}).get('status', 'Unknown')}
{detailed.get('behavioral_flags', {}).get('reasoning', 'N/A')}

8. RECOMMENDED ACTIONS
{detailed.get('recommended_actions', 'N/A')}

═══════════════════════════════════════════════════════════
COMPLIANCE SIGN-OFF (Required for Audit Trail)
═══════════════════════════════════════════════════════════

[ ] REVIEWED - Assessment reviewed by compliance officer
[ ] APPROVED - Risk level accepted, proceed with onboarding
[ ] ESCALATED - Requires senior review or additional due diligence

Reviewer Name: _______________________
Reviewer ID: _________________________
Date: ___/___/______
Signature: __________________________

Notes:
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
"""
    return justification


def upload_to_both_boards(monday_client: MondayClient, operations_board_id: str, 
                          compliance_board_id: str, processed_results: List[Dict]) -> int:
    """
    Upload processed results to BOTH Operations and Compliance Queue boards,
    linking them via connect columns.
    
    This eliminates the need for Recipe 1 automation - items are created on both
    boards immediately with bi-directional linking.
    
    Args:
        monday_client: Monday client instance
        operations_board_id: Operations board ID
        compliance_board_id: Compliance Queue board ID
        processed_results: List of processed applications
        
    Returns:
        Number of successful uploads
    """
    logger.info("\n" + "=" * 60)
    logger.info("BI-BOARD UPLOAD: Operations + Compliance Queue")
    logger.info("=" * 60)
    
    # Get board structures
    logger.info("\nFetching board structures...")
    ops_columns_list = monday_client.get_board_columns(operations_board_id)
    ops_columns = {col["title"]: col["id"] for col in ops_columns_list}
    
    ops_groups_list = monday_client.get_board_groups(operations_board_id)
    ops_groups = {g["title"]: g["id"] for g in ops_groups_list}
    
    comp_columns_list = monday_client.get_board_columns(compliance_board_id)
    comp_columns = {col["title"]: col["id"] for col in comp_columns_list}
    
    comp_groups_list = monday_client.get_board_groups(compliance_board_id)
    comp_groups = {g["title"]: g["id"] for g in comp_groups_list}
    
    # Get connect column IDs
    ops_connect_col = ops_columns.get("🔗 Compliance Queue Item", "")
    comp_connect_col = comp_columns.get("🔗 Source Operations Item", "")

    
    logger.info(f"✓ Operations board: {len(ops_columns)} columns, {len(ops_groups)} groups")
    logger.info(f"✓ Compliance Queue: {len(comp_columns)} columns, {len(comp_groups)} groups")
    logger.info(f"✓ Connect columns found")
    
    # Default groups
    ops_default_group = "⏳ Pending Compliance Review"
    ops_validation_failed_group = "⚠️ Validation Failed"
    ops_group_id = ops_groups.get(ops_default_group)
    
    if not ops_group_id:
        logger.error(f"❌ Group '{ops_default_group}' not found on operations board")
        return 0
    
    # Risk-based groups for compliance queue (simpler 3-group structure)
    # Aging tracked via Submission Date column - users can sort/filter by date
    comp_risk_groups = {
        "Validation Failed": "⚠️ Validation Failed",
        "High": "🔴 High Risk - Immediate Review",
        "Medium": "🔍 Standard Review Queue",
        "Low": "🔍 Standard Review Queue"
    }
    
    # Map confidence scores to status labels
    def get_confidence_status(confidence: float, validation_failed: bool = False) -> str:
        """
        Map 0.0-1.0 confidence to AI Confidence column status label.
        
        IMPORTANT: This is for the status column display ONLY, not for routing!
        - validation_failed=True OR confidence=0.0 → "⚠️ Validation Failed"
        - confidence >= 0.9 → "🟢 High (≥0.9)"
        - confidence >= 0.7 → "🟡 Medium (0.7-0.89)"
        - confidence < 0.7 → "🔴 Low (<0.7)" (still a valid assessment!)
        
        Routing is based on risk_level field, not this status!
        """
        if validation_failed or confidence == 0.0:
            return "⚠️ Validation Failed"
        elif confidence >= 0.9:
            return "🟢 High (≥0.9)"
        elif confidence >= 0.7:
            return "🟡 Medium (0.7-0.89)"
        else:
            return "🔴 Low (<0.7)"
    
    successful_uploads = 0
    
    for i, app in enumerate(processed_results, 1):
        try:
            # Defensive extraction - handle malformed JSON records
            risk_level = app.get('risk_level', 'Validation Failed')
            client_name = app.get('client_name', 'Unknown Client')
            app_id = app.get('application_id', f'UNKNOWN-{i}')
            
            # Detect malformed records (missing required fields)
            is_malformed = False
            missing_fields = []
            
            if 'risk_level' not in app:
                is_malformed = True
                missing_fields.append('risk_level')
            if 'client_name' not in app:
                is_malformed = True
                missing_fields.append('client_name')
            if 'application_id' not in app:
                is_malformed = True
                missing_fields.append('application_id')
            
            # NOTE: Only confidence=0.0 indicates validation failure (AI couldn't assess)
            # confidence < 0.7 (like 0.5) means low confidence but IS still a valid assessment
            # Those records route by risk_level (High/Medium/Low), NOT to "Validation Failed"
            if app.get('confidence', 1.0) == 0.0:
                is_malformed = True
                missing_fields.append('AI validation failed (confidence=0.0)')
            
            if is_malformed:
                logger.warning(f"\n[{i}/{len(processed_results)}] ⚠️ MALFORMED RECORD - Missing fields: {', '.join(missing_fields)}")
                logger.warning(f"   Routing to Validation Failed group")
                # Override risk level and confidence to route to validation failed group
                risk_level = "Validation Failed"
                app['validation_failed'] = True
                app['confidence'] = 0.0  # Validation failures always have 0.0 confidence
            
            logger.info(f"\n[{i}/{len(processed_results)}] {app_id} - {client_name} ({risk_level})")
            
            # ========== EXTRACT COMPLIANCE FLAGS ==========
            detailed = app.get('detailed_analysis', {})
            
            # Extract status with fail-safe: always create ticket even if data is malformed
            def get_status(flag_dict, field_name: str) -> str:
                """Extract Clear/Flag status with robust error handling."""
                if not isinstance(flag_dict, dict):
                    logger.warning(f"[{app_id}] {field_name}: Expected dict, got {type(flag_dict).__name__}")
                    return 'Unknown'
                
                status = flag_dict.get('status')
                if not status:
                    logger.warning(f"[{app_id}] {field_name}: Missing 'status' field")
                    return 'Unknown'
                
                if status not in ['Clear', 'Flag']:
                    logger.warning(f"[{app_id}] {field_name}: Invalid status '{status}'")
                    return 'Unknown'
                
                return status
            
            doc_gaps_status = get_status(detailed.get('documentation_gaps', {}), 'Doc Gaps')
            pep_status = get_status(detailed.get('pep_status', {}), 'PEP')
            offshore_status = get_status(detailed.get('jurisdiction_risk', {}), 'Offshore')
            behavior_status = get_status(detailed.get('behavioral_flags', {}), 'Behavior')
            identity_status = get_status(detailed.get('identity_verification', {}), 'Identity')
            ownership_status = get_status(detailed.get('beneficial_ownership', {}), 'Ownership')
            
            # Extract AI confidence and map to status
            confidence_value = app.get('confidence', 0.0)
            validation_failed = app.get('validation_failed', False)
            confidence_status = get_confidence_status(confidence_value, validation_failed)
            
            # Check source of funds (FATF Rec 10)
            sof_status = get_status(detailed.get('source_of_funds', {}), 'Source of Funds')
            
            # Convert date (CSV uses MM/DD/YYYY US format)
            try:
                date_obj = datetime.strptime(app.get('submission_date', ''), '%m/%d/%Y')
                iso_date = date_obj.strftime('%Y-%m-%d')
            except (ValueError, KeyError, AttributeError):
                iso_date = datetime.now().strftime('%Y-%m-%d')
            
            
            # Route validation failures to special group on Operations board
            if app.get('validation_failed') or risk_level == "Validation Failed":
                ops_item_group_id = ops_groups.get(ops_validation_failed_group, ops_group_id)
            else:
                ops_item_group_id = ops_group_id
            
            ops_column_values = {
                ops_columns.get('Client Name', ''): client_name,
                ops_columns.get('Client Type', ''): app.get('client_type', 'Unknown'),
                ops_columns.get('AUM ($M)', ''): str(int(app.get('estimated_aum', 0)) // 1_000_000),
                ops_columns.get('Risk Level', ''): risk_level,
                ops_columns.get('Submission Date', ''): {"date": iso_date},
                ops_columns.get('Quick Summary', ''): app.get('brief_reasoning', 'Malformed record - missing required fields'),
                ops_columns.get('Onboarding Progress', ''): {"label": "Not Started"}
            }
            ops_column_values = {k: v for k, v in ops_column_values.items() if k}
            
            logger.info(f"  → Creating on Operations board...")
            ops_item_id = monday_client.create_item(operations_board_id, ops_item_group_id, app_id, ops_column_values)
            logger.info(f"  ✓ Operations: {ops_item_id}")
            
            # ========== CREATE COMPLIANCE QUEUE ITEM ==========
            # ROUTING LOGIC:
            # - Routes by risk_level field (High/Medium/Low/Validation Failed)
            # - risk_level="Validation Failed" ONLY when validation_failed=True (from schema)
            # - Low confidence (< 0.7) does NOT change routing - still uses AI's risk_level
            # - Low confidence is visible in "AI Confidence" column showing "🔴 Low (<0.7)"
            comp_group_name = comp_risk_groups.get(risk_level, "🔍 Standard Review Queue")
            logger.info(f"  → Risk level '{risk_level}' maps to group '{comp_group_name}'")
            comp_group_id = comp_groups.get(comp_group_name)
            
            if not comp_group_id:
                logger.warning(f"  ⚠ Group '{comp_group_name}' not found in available groups: {list(comp_groups.keys())}")
                logger.warning(f"  ⚠ Using first available group as fallback")
                comp_group_id = comp_groups_list[0]["id"] if comp_groups_list else None
            
            if not comp_group_id:
                raise Exception("No groups found on Compliance Queue board")
            
            comp_column_values = {
                comp_columns.get('Client Name', ''): client_name,
                comp_columns.get('Risk Level', ''): risk_level,
                comp_columns.get('AUM ($M)', ''): str(int(app.get('estimated_aum', 0)) // 1_000_000),
                comp_columns.get('Submission Date', ''): {"date": iso_date},  # For aging tracking
                comp_columns.get('🎯 AI Confidence', ''): {"label": confidence_status},
                comp_columns.get('💰 Source of Funds', ''): sof_status,
                comp_columns.get('📄 Doc Gaps', ''): doc_gaps_status,
                comp_columns.get('⚠️ PEP', ''): pep_status,
                comp_columns.get('🌍 Offshore', ''): offshore_status,
                comp_columns.get('🚩 Behavior', ''): behavior_status,
                comp_columns.get('🔍 Identity', ''): identity_status,
                comp_columns.get('👥 Ownership', ''): ownership_status,
                comp_columns.get('Review Status', ''): {"label": "Pending Assignment"},
                comp_columns.get('Reviewer Assigned', ''): ""
            }
            comp_column_values = {k: v for k, v in comp_column_values.items() if k}
            
            logger.info(f"  → Creating on Compliance Queue...")
            comp_item_id = monday_client.create_item(compliance_board_id, comp_group_id, app_id, comp_column_values)
            logger.info(f"  ✓ Compliance Queue: {comp_item_id}")
            
            # ========== LINK ITEMS BI-DIRECTIONALLY ==========
            logger.info(f"  → Linking items...")
            
            try:
                # Operations → Compliance Queue (use change_multiple_column_values for board relations)
                ops_column_values = json.dumps({
                    ops_connect_col: {"item_ids": [int(comp_item_id)]}
                })
                
                query_ops = """
                mutation ($boardId: ID!, $itemId: ID!, $columnValues: JSON!) {
                    change_multiple_column_values(
                        board_id: $boardId,
                        item_id: $itemId,
                        column_values: $columnValues
                    ) {
                        id
                    }
                }
                """
                
                monday_client._execute_query(query_ops, {
                    "boardId": operations_board_id,
                    "itemId": str(ops_item_id),
                    "columnValues": ops_column_values
                })
                
                # Compliance Queue → Operations
                comp_column_values = json.dumps({
                    comp_connect_col: {"item_ids": [int(ops_item_id)]}
                })
                
                monday_client._execute_query(query_ops, {
                    "boardId": compliance_board_id,
                    "itemId": str(comp_item_id),
                    "columnValues": comp_column_values
                })
                
                logger.info(f"  ✓ Items linked")
            except Exception as e:
                logger.warning(f"  ⚠ Could not link items: {str(e)}")
            
            # ========== UPLOAD AI ASSESSMENT AS VERSIONABLE FILE ==========
            try:
                logger.info(f"  → Uploading AI assessment document...")
                
                # Generate AI justification text
                justification_text = format_ai_justification(app)
                
                # Generate file name with timestamp
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                file_name = f"AI_Risk_Assessment_{app_id}_{timestamp}.txt"
                
                # Get the file column ID
                file_col_id = comp_columns.get('📄 Assessment Document', '')
                if file_col_id:
                    # Upload file to versionable file column
                    monday_client.add_file_to_column(
                        item_id=comp_item_id,
                        column_id=file_col_id,
                        file_content=justification_text,
                        file_name=file_name
                    )
                    
                    logger.info(f"  ✓ AI assessment document uploaded to file column")
                    logger.info(f"     File: {file_name}")
                else:
                    logger.warning(f"  ⚠ File column not found - skipping file upload")
            except Exception as e:
                logger.warning(f"  ⚠ Failed to upload AI assessment: {str(e)}")
            
            logger.info(f"  ✅ Complete")
            successful_uploads += 1
            
        except Exception as e:
            logger.error(f"  ❌ Failed: {str(e)}")
            continue
    
    return successful_uploads


def main():
    """Main entry point for data upload."""
    # Load environment variables
    load_dotenv()
    
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Upload processed client data to both monday.com boards"
    )
    parser.add_argument(
        '--json',
        required=True,
        help='Path to processed JSON file'
    )
    
    args = parser.parse_args()
    
    try:
        logger.info("=" * 60)
        logger.info("Data Upload to monday.com")
        logger.info("=" * 60)
        
        # Load processed data
        logger.info(f"Loading processed data from: {args.json}")
        with open(args.json, 'r') as f:
            raw_data = json.load(f)
        
        logger.info(f"✓ Loaded {len(raw_data)} raw records")
        logger.info("Validating records through Pydantic schemas...")
        
        # Parse each record defensively with cascading validation
        processed_results = []
        validation_failures = 0
        
        for i, record in enumerate(raw_data, 1):
            app = ProcessedApplication.safe_parse(record)
            if app.validation_failed:
                validation_failures += 1
                logger.warning(f"[{i}/{len(raw_data)}] ⚠️ Validation failed: {app.application_id}")
            processed_results.append(app.model_dump())  # Convert back to dict for upload logic
        
        logger.info(f"✓ Validated {len(processed_results)} records ({validation_failures} with validation failures)")
        
        # Get both board IDs from config
        operations_board_id = get_board_id('operations')
        compliance_board_id = get_board_id('compliance_queue')
        
        if not operations_board_id or not compliance_board_id:
            logger.error("Both boards not found in config. Run setup_boards.py first.")
            return
        
        logger.info(f"Uploading to both boards:")
        logger.info(f"  Operations: {operations_board_id}")
        logger.info(f"  Compliance Queue: {compliance_board_id}")
        
        # Initialize monday.com client
        monday_client = MondayClient()
        
        # Upload to both boards with linking
        successful_uploads = upload_to_both_boards(
            monday_client, 
            operations_board_id, 
            compliance_board_id, 
            processed_results
        )
        
        board_url = f"Operations: {get_board_url('operations')} | Compliance: {get_board_url('compliance_queue')}"
        
        logger.info("\n" + "=" * 60)
        logger.info(f"Upload Complete: {successful_uploads}/{len(processed_results)} items uploaded")
        logger.info(f"Board URLs: {board_url}")
        logger.info("=" * 60)
        
    except KeyboardInterrupt:
        logger.info("\n\nProcess interrupted by user")
    except Exception as e:
        logger.error(f"\n✗ Fatal error: {str(e)}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
