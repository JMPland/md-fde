"""
Automation Recipe Definitions - Infrastructure as Code

This module defines monday.com automation recipes as Python data structures.
Recipes are version-controlled and deployed programmatically via GraphQL API.

Recipe Structure:
    - name: Human-readable recipe name
    - trigger: What event activates the automation
    - actions: List of actions to perform when triggered
    - board_type: Which board this recipe applies to ('operations' or 'compliance_queue')
"""

# Recipe 1: Operations Board → Compliance Queue Board
# Trigger: When Compliance Status changes to "Under Review"
# Action: Create item in Compliance Queue with mapped data
OPERATIONS_TO_QUEUE_RECIPE = {
    "name": "Send to Compliance Review Queue",
    "board_type": "operations",
    "trigger": {
        "type": "status_change",
        "column": "Compliance Status",
        "from_status": None,  # Any status
        "to_status": "Under Review"
    },
    "actions": [
        {
            "type": "create_item",
            "target_board": "compliance_queue",
            "target_group": "🔴 High Risk - Priority",  # Will be determined by Risk Level
            "column_mappings": {
                "Application ID": "Application ID",
                "Client Name": "Client Name",
                "Risk Level": "Risk Level",
                "AUM ($M)": "AUM ($M)"
            },
            "set_columns": {
                "Review Status": "Pending Assignment"
            }
        },
        {
            "type": "create_update",
            "target": "current_item",
            "body": "🔄 Moved to Compliance Queue for review | {timestamp}"
        }
    ]
}

# Recipe 2: Compliance Queue → Operations Board (Approved)
# Trigger: When Review Status changes to "Approved"
# Action: Update connected Operations board item
QUEUE_APPROVED_RECIPE = {
    "name": "Sync Approval to Operations Board",
    "board_type": "compliance_queue",
    "trigger": {
        "type": "status_change",
        "column": "Review Status",
        "from_status": None,
        "to_status": "Approved"
    },
    "actions": [
        {
            "type": "update_connected_item",
            "target_board": "operations",
            "column_updates": {
                "Compliance Status": "Approved",
                "Onboarding Progress": "Not Started"
            }
        },
        {
            "type": "move_connected_item_to_group",
            "target_board": "operations",
            "group_name": "🔄 Onboarding in Progress"
        },
        {
            "type": "create_update",
            "target": "connected_item",
            "body": "✅ Compliance review completed - Approved by {user} | {timestamp}"
        }
    ]
}

# Recipe 3: Compliance Queue → Operations Board (Rejected)
# Trigger: When Review Status changes to "Rejected"
# Action: Update connected Operations board item, flag for additional info
QUEUE_REJECTED_RECIPE = {
    "name": "Flag Rejected Items for Additional Info",
    "board_type": "compliance_queue",
    "trigger": {
        "type": "status_change",
        "column": "Review Status",
        "from_status": None,
        "to_status": "Rejected"
    },
    "actions": [
        {
            "type": "update_connected_item",
            "target_board": "operations",
            "column_updates": {
                "Compliance Status": "Additional Info Required"
            }
        },
        {
            "type": "create_update",
            "target": "connected_item",
            "body": "⚠️ Compliance review - Additional information required | {timestamp}"
        }
    ]
}

# All recipes for deployment
ALL_RECIPES = [
    OPERATIONS_TO_QUEUE_RECIPE,
    QUEUE_APPROVED_RECIPE,
    QUEUE_REJECTED_RECIPE
]


def get_recipes_for_board(board_type: str):
    """
    Get all automation recipes for a specific board.
    
    Args:
        board_type: 'operations' or 'compliance_queue'
        
    Returns:
        List of recipe dictionaries
    """
    return [r for r in ALL_RECIPES if r["board_type"] == board_type]
