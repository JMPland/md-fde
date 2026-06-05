"""
Configuration management for monday.com board IDs.

Manages config/board_config.json file for storing board metadata.
"""
import json
import os
from typing import Dict, Optional
from datetime import datetime


CONFIG_FILE = "config/board_config.json"

DEFAULT_CONFIG = {
    "boards": {
        "compliance": None,
        "operations": None,
        "risk": None,
        "revenue": None
    }
}


def load_board_config() -> Dict:
    """
    Load board configuration from config/board_config.json.
    
    Returns:
        Dictionary with board metadata
    """
    # Create config directory if it doesn't exist
    os.makedirs("config", exist_ok=True)
    
    if not os.path.exists(CONFIG_FILE):
        return DEFAULT_CONFIG.copy()
    
    try:
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Warning: Could not load {CONFIG_FILE}: {e}")
        return DEFAULT_CONFIG.copy()


def save_board_config(boards: Dict) -> None:
    """
    Save board configuration to config/board_config.json.
    
    Args:
        boards: Dictionary with board metadata
    """
    # Create config directory if it doesn't exist
    os.makedirs("config", exist_ok=True)
    
    config = {"boards": boards}
    
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"✓ Board configuration saved to {CONFIG_FILE}")
    except IOError as e:
        print(f"Error: Could not save {CONFIG_FILE}: {e}")


def get_board_id(board_type: str) -> Optional[str]:
    """
    Get board ID for a specific board type.
    
    Args:
        board_type: Type of board ('compliance', 'operations', 'risk', 'revenue')
        
    Returns:
        Board ID string or None if not found
    """
    config = load_board_config()
    board_info = config.get("boards", {}).get(board_type)
    
    if board_info is None:
        return None
    
    if isinstance(board_info, dict):
        return board_info.get("id")
    
    # Legacy format: just the ID string
    return board_info


def save_board(board_type: str, board_id: str, board_name: str, board_url: str) -> None:
    """
    Save a single board's metadata to config.
    
    Args:
        board_type: Type of board ('compliance', 'operations', 'risk', 'revenue')
        board_id: monday.com board ID
        board_name: Human-readable board name
        board_url: Full URL to the board
    """
    config = load_board_config()
    
    config["boards"][board_type] = {
        "id": board_id,
        "name": board_name,
        "url": board_url,
        "created": datetime.now().isoformat()
    }
    
    save_board_config(config["boards"])


def get_board_url(board_type: str) -> Optional[str]:
    """
    Get board URL for a specific board type.
    
    Args:
        board_type: Type of board ('compliance', 'operations', 'risk', 'revenue')
        
    Returns:
        Board URL string or None if not found
    """
    config = load_board_config()
    board_info = config.get("boards", {}).get(board_type)
    
    if board_info is None:
        return None
    
    if isinstance(board_info, dict):
        return board_info.get("url")
    
    # Fallback: construct URL from ID
    board_id = board_info
    return f"https://monday.com/boards/{board_id}" if board_id else None


def list_boards() -> Dict[str, Optional[Dict]]:
    """
    List all configured boards.
    
    Returns:
        Dictionary mapping board types to their metadata
    """
    config = load_board_config()
    return config.get("boards", {})
