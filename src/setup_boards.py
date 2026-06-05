"""
Board Setup Script - Create monday.com board structures

Creates both Operations and Compliance Queue boards with bi-directional linking.
Saves board IDs to config/board_config.json for use by other scripts.

Usage:
    uv run python src/setup_boards.py
"""
import sys
import os
# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from dotenv import load_dotenv

from src.monday.client import MondayClient
from src.config import save_board

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_operations_board_main(monday_client: MondayClient, board_name: str = "Client Intake & Operations"):
    """
    Create main operations board with AI-processed client data.
    This is where raw applications land after AI processing.
    
    Args:
        monday_client: MondayClient instance
        board_name: Name of the board to create
        
    Returns:
        Board ID and URL
    """
    logger.info(f"\nCreating board: {board_name}")
    board_id = monday_client.create_board(board_name)
    
    # Create columns
    # Note: Application ID is used as the item name, not a separate column
    logger.info("Configuring board columns...")
    monday_client.create_column(board_id, "Client Name", "text")
    monday_client.create_column(board_id, "Client Type", "text")
    monday_client.create_column(board_id, "AUM ($M)", "numbers")
    monday_client.create_column(board_id, "Risk Level", "text")
    monday_client.create_column(board_id, "Submission Date", "date")
    
    # Age Status formula - auto-calculates priority based on submission date
    # New (≤2 days) | Aging (3-4 days) | Urgent (≥5 days)
    age_formula = 'IF(DAYS(TODAY(), {Submission Date}) <= 2, "New", IF(AND(DAYS(TODAY(), {Submission Date}) > 2, DAYS(TODAY(), {Submission Date}) < 5), "Aging", IF(DAYS(TODAY(), {Submission Date}) >= 5, "Urgent", "")))'
    age_formula_settings = {"formula": age_formula}
    monday_client.create_column(board_id, "Age Status", "formula", age_formula_settings)
    
    monday_client.create_column(board_id, "Quick Summary", "text")
    
    # Note: Compliance flag columns (📄 Doc Gaps, ⚠️ PEP, etc.) are on Compliance Queue board only
    
    # Status columns for workflow tracking
    logger.info("Creating status columns...")
    
    # Note: Compliance Status is a mirror column (created by setup_automations.py)
    # that automatically displays Review Status from the Compliance Queue board.
    # This provides real-time sync with no automation needed.
    
    # Onboarding Progress
    onboarding_status_settings = {
        "labels": {
            "0": "Not Started",
            "1": "In-Progress",
            "2": "Complete"
        }
    }
    monday_client.create_column(board_id, "Onboarding Progress", "status", onboarding_status_settings)
    
    logger.info("✓ Created 8 columns (6 text + 1 formula + 1 status, Compliance Status via mirror column)")
    
    # Create risk-based groups
    logger.info("Creating workflow groups...")
    monday_client.create_group(board_id, "⚠️ Validation Failed")
    monday_client.create_group(board_id, "⏳ Pending Compliance Review")
    monday_client.create_group(board_id, "🔄 Onboarding in Progress")
    
    # Delete default group
    logger.info("Removing default group...")
    try:
        monday_client.delete_default_group(board_id)
    except Exception as e:
        logger.warning(f"Could not delete default group: {str(e)}")
    
    board_url = f"https://monday.com/boards/{board_id}"
    logger.info(f"✓ Operations board created: {board_url}")
    
    return board_id, board_url


def create_compliance_queue_board(monday_client: MondayClient, board_name: str = "Compliance Review Queue"):
    """
    Create compliance review queue board (secondary board for Priya's team).
    This is a lighter structure for tracking compliance reviews.
    
    Args:
        monday_client: MondayClient instance
        board_name: Name of the board to create
        
    Returns:
        Board ID and URL
    """
    logger.info(f"\nCreating board: {board_name}")
    board_id = monday_client.create_board(board_name)
    
    # Create columns
    # Note: Application ID is used as the item name, not a separate column
    logger.info("Configuring board columns...")
    monday_client.create_column(board_id, "Client Name", "text")
    monday_client.create_column(board_id, "Risk Level", "text")
    monday_client.create_column(board_id, "AUM ($M)", "numbers")
    monday_client.create_column(board_id, "Submission Date", "date")  # For aging tracking
    
    # AI confidence indicator (for HITL routing visibility)
    # Index mapping to monday.com's default colors: 0=Orange, 1=Green, 2=Red, 3=Gray
    confidence_settings = {
        "labels": {
            "0": "🟡 Medium (0.7-0.89)",  # Index 0 = Orange/Amber (Medium confidence)
            "1": "🟢 High (≥0.9)",         # Index 1 = Green (High confidence)
            "2": "🔴 Low (<0.7)",          # Index 2 = Red (Low confidence)
            "3": "⚠️ Validation Failed"   # Index 3 = Gray/Warning
        }
    }
    monday_client.create_column(board_id, "🎯 AI Confidence", "status", confidence_settings)
    
    # Compliance flag columns (detailed review data)
    monday_client.create_column(board_id, '💰 Source of Funds', 'text')  # FATF Rec 10
    monday_client.create_column(board_id, '📄 Doc Gaps', 'text')
    monday_client.create_column(board_id, '⚠️ PEP', 'text')
    monday_client.create_column(board_id, '🌍 Offshore', 'text')
    monday_client.create_column(board_id, '🚩 Behavior', 'text')
    monday_client.create_column(board_id, '🔍 Identity', 'text')
    monday_client.create_column(board_id, '👥 Ownership', 'text')
    
    # Review status
    review_status_settings = {
        "labels": {
            "0": "In Review",
            "1": "Approved",
            "3": "Pending Assignment",
            "2": "Rejected"
        }
    }
    monday_client.create_column(board_id, "Review Status", "status", review_status_settings)
    monday_client.create_column(board_id, "Reviewer Assigned", "text")
    monday_client.create_column(board_id, "📄 Assessment Document", "file")  # Versionable file column
    
    # Note: Age Status will be mirrored from Operations board via setup_automations.py
    
    logger.info("✓ Created 15 columns (1 AI confidence + 7 compliance flags + core fields + versionable file, Age Status mirrored from Operations)")
    logger.info("")
    logger.info("📋 BOARD VIEWS CONFIGURATION:")
    logger.info("   After board creation, manually create two views in monday.com UI:")
    logger.info("   ")
    logger.info("   1. 📊 TRIAGE VIEW (default):")
    logger.info("      Columns: Risk Level, 🎯 AI Confidence, Review Status, Reviewer Assigned, Age Status")
    logger.info("      Purpose: Clean executive/manager view for prioritization")
    logger.info("   ")
    logger.info("   2. 🔍 DETAILED ANALYSIS VIEW:")
    logger.info("      Columns: All 15 columns")
    logger.info("      Purpose: Analyst deep-dive with full regulatory breakdown")
    logger.info("   ")
    logger.info("   Note: monday.com API does not support programmatic view creation.")
    logger.info("   Views must be created via UI: Board menu → Views → Add View")
    
    # Create review groups (simpler 3-group structure)
    # Aging tracked via Submission Date column + sorting/filtering
    logger.info("Creating review groups...")
    monday_client.create_group(board_id, "⚠️ Validation Failed")
    monday_client.create_group(board_id, "🔴 High Risk - Immediate Review")
    monday_client.create_group(board_id, "🔍 Standard Review Queue")
    monday_client.create_group(board_id, "✅ Cleared for Onboarding")
    
    # Delete default group
    logger.info("Removing default group...")
    try:
        monday_client.delete_default_group(board_id)
    except Exception as e:
        logger.warning(f"Could not delete default group: {str(e)}")
    
    board_url = f"https://monday.com/boards/{board_id}"
    logger.info(f"✓ Compliance queue board created: {board_url}")
    
    return board_id, board_url


# ============================================================================
# AUTOMATION SETUP FUNCTIONS (Connect Columns & Mirror Columns)
# ============================================================================


def setup_connect_column(monday_client: MondayClient, source_board_id: str, 
                         target_board_id: str, column_title: str) -> str:
    """
    Create a Connect Column (board relation) to link items between boards.
    
    Args:
        monday_client: MondayClient instance
        source_board_id: Board where connect column will be created
        target_board_id: Board to connect to
        column_title: Title for the connect column
        
    Returns:
        Column ID of created connect column
    """
    logger.info(f"Creating connect column '{column_title}' linking to board {target_board_id}")
    
    # monday.com's board_relation column type
    query = """
    mutation ($boardId: ID!, $title: String!, $columnType: ColumnType!, $defaults: JSON!) {
        create_column (board_id: $boardId, title: $title, column_type: $columnType, defaults: $defaults) {
            id
            title
            type
        }
    }
    """
    
    variables = {
        "boardId": source_board_id,
        "title": column_title,
        "columnType": "board_relation",
        "defaults": f'{{"boardIds": [{target_board_id}]}}'
    }
    
    try:
        result = monday_client._execute_query(query, variables)
        column_id = result["create_column"]["id"]
        logger.info(f"✓ Connect column created: {column_id}")
        return column_id
    except Exception as e:
        logger.error(f"✗ Failed to create connect column: {str(e)}")
        raise


def setup_mirror_column(monday_client: MondayClient, board_id: str, 
                        connect_column_id: str, mirror_column_title: str,
                        source_column_id: str) -> str:
    """
    Create a Mirror Column to display data from connected items.
    
    Args:
        monday_client: MondayClient instance
        board_id: Board where mirror column will be created
        connect_column_id: ID of the connect column to mirror from
        mirror_column_title: Title for the mirror column
        source_column_id: ID of column to mirror from connected board
        
    Returns:
        Column ID of created mirror column
    """
    logger.info(f"Creating mirror column '{mirror_column_title}'")
    
    query = """
    mutation ($boardId: ID!, $title: String!, $columnType: ColumnType!, $defaults: JSON!) {
        create_column (board_id: $boardId, title: $title, column_type: $columnType, defaults: $defaults) {
            id
            title
            type
        }
    }
    """
    
    variables = {
        "boardId": board_id,
        "title": mirror_column_title,
        "columnType": "mirror",
        "defaults": f'{{"mirrorColumnId": "{source_column_id}", "linkToItemColumn": "{connect_column_id}"}}'
    }
    
    try:
        result = monday_client._execute_query(query, variables)
        column_id = result["create_column"]["id"]
        logger.info(f"✓ Mirror column created: {column_id}")
        return column_id
    except Exception as e:
        logger.error(f"✗ Failed to create mirror column: {str(e)}")
        logger.warning("Note: Mirror columns may require manual setup in some monday.com accounts")
        return None


def setup_operations_board_automation(monday_client: MondayClient, operations_board_id: str, 
                                      compliance_board_id: str):
    """
    Setup automation infrastructure on Operations board.
    
    Creates:
    - Connect column linking to Compliance Queue board
    - Mirror column displaying Review Status from Compliance Queue
    
    Args:
        monday_client: MondayClient instance
        operations_board_id: Operations board ID
        compliance_board_id: Compliance Queue board ID
    """
    logger.info("\n" + "=" * 70)
    logger.info("Setting up Operations Board Connect Columns")
    logger.info("=" * 70)
    
    # Create connect column to Compliance Queue
    try:
        connect_col_id = setup_connect_column(
            monday_client, 
            operations_board_id, 
            compliance_board_id,
            "🔗 Compliance Queue Item"
        )
        logger.info(f"✓ Operations board can now link to Compliance Queue items")
    except Exception as e:
        logger.error(f"✗ Failed to create connect column: {str(e)}")
        return
    
    # Get Compliance Queue columns to find Review Status column ID
    try:
        compliance_columns = monday_client.get_board_columns(compliance_board_id)
        review_status_col = next((c for c in compliance_columns if c["title"] == "Review Status"), None)
        
        if review_status_col:
            # Create mirror column to show Review Status
            # Note: Named "Compliance Status" to match user expectations
            # Automatically syncs with Compliance Queue - no automation needed
            mirror_col_id = setup_mirror_column(
                monday_client,
                operations_board_id,
                connect_col_id,
                "Compliance Status",
                review_status_col["id"]
            )
            if mirror_col_id:
                logger.info(f"✓ Mirror column 'Compliance Status' displays live Review Status from Compliance Queue")
        else:
            logger.warning("Review Status column not found on Compliance Queue board")
    except Exception as e:
        logger.warning(f"Could not create mirror column: {str(e)}")
    
    logger.info("✅ Operations Board connect columns ready")


def setup_compliance_queue_automation(monday_client: MondayClient, compliance_board_id: str, 
                                      operations_board_id: str):
    """
    Setup automation infrastructure on Compliance Queue board.
    
    Creates:
    - Connect column linking back to Operations board
    - Mirror column displaying Age Status from Operations board
    
    Args:
        monday_client: MondayClient instance
        compliance_board_id: Compliance Queue board ID
        operations_board_id: Operations board ID
    """
    logger.info("\n" + "=" * 70)
    logger.info("Setting up Compliance Queue Board Connect Columns")
    logger.info("=" * 70)
    
    # Create connect column to Operations board
    try:
        connect_col_id = setup_connect_column(
            monday_client,
            compliance_board_id,
            operations_board_id,
            "🔗 Source Operations Item"
        )
        logger.info(f"✓ Compliance Queue can now link back to Operations items")
    except Exception as e:
        logger.error(f"✗ Failed to create connect column: {str(e)}")
        return
    
    # Get Operations board columns to find Age Status column ID
    try:
        operations_columns = monday_client.get_board_columns(operations_board_id)
        age_status_col = next((c for c in operations_columns if c["title"] == "Age Status"), None)
        
        if age_status_col:
            # Create mirror column to show Age Status from Operations board
            # This allows compliance team to see aging priority without switching boards
            mirror_col_id = setup_mirror_column(
                monday_client,
                compliance_board_id,
                connect_col_id,
                "Age Status",
                age_status_col["id"]
            )
            if mirror_col_id:
                logger.info(f"✓ Mirror column 'Age Status' displays live aging priority from Operations board")
        else:
            logger.warning("Age Status column not found on Operations board")
    except Exception as e:
        logger.warning(f"Could not create Age Status mirror column: {str(e)}")
    
    logger.info("✅ Compliance Queue connect columns ready")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================


def main():
    """Main entry point for board setup."""
    # Load environment variables
    load_dotenv()
    
    try:
        logger.info("=" * 70)
        logger.info("Board Setup - Create monday.com Structures")
        logger.info("=" * 70)
        logger.info("Creating both boards with bi-directional linking...")
        
        # Initialize monday.com client
        monday_client = MondayClient()
        
        # Create Operations board
        board_id, board_url = create_operations_board_main(monday_client)
        save_board("operations", board_id, "Client Intake & Operations", board_url)
        operations_id = board_id
        
        # Create Compliance Queue board
        board_id, board_url = create_compliance_queue_board(monday_client)
        save_board("compliance_queue", board_id, "Compliance Review Queue", board_url)
        compliance_id = board_id
        
        # Setup connect columns for bi-directional linking
        logger.info("\n" + "=" * 70)
        logger.info("Setting up Connect Columns for Bi-Directional Linking")
        logger.info("=" * 70)
        
        setup_operations_board_automation(monday_client, operations_id, compliance_id)
        setup_compliance_queue_automation(monday_client, compliance_id, operations_id)
        
        logger.info("\n" + "=" * 70)
        logger.info("✅ Board Setup Complete")
        logger.info("=" * 70)
        logger.info("Both boards created with bi-directional linking!")
        logger.info("- Operations board has 'Compliance Status' mirror column")
        logger.info("- Compliance Queue has 'Age Status' mirror column")
        logger.info("Board IDs saved to config/board_config.json")
        
    except KeyboardInterrupt:
        logger.info("\n\nProcess interrupted by user")
    except Exception as e:
        logger.error(f"\n✗ Fatal error: {str(e)}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
