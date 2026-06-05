"""
Monday.com GraphQL API client for creating boards and managing items.
"""
import os
import json
import logging
from typing import Dict, List, Optional
import requests
import time

logger = logging.getLogger(__name__)


class MondayClient:
    """Client for interacting with monday.com GraphQL API."""
    
    API_URL = "https://api.monday.com/v2"
    
    def __init__(self, api_token: Optional[str] = None):
        """
        Initialize the monday.com client.
        
        Args:
            api_token: monday.com API token (defaults to MONDAY_API_TOKEN env variable)
        """
        self.api_token = api_token or os.getenv('MONDAY_API_TOKEN')
        if not self.api_token:
            raise ValueError("Monday.com API token not provided. Set MONDAY_API_TOKEN environment variable.")
        
        self.headers = {
            "Authorization": self.api_token,
            "Content-Type": "application/json"
        }
        logger.info("Initialized MondayClient")
    
    def _execute_query(self, query: str, variables: Optional[Dict] = None, 
                      retry_count: int = 5) -> Dict:
        """
        Execute a GraphQL query against monday.com API with rate limit handling.
        
        Args:
            query: GraphQL query string
            variables: Optional variables for the query
            retry_count: Number of retries on failure (default 5 for rate limits)
            
        Returns:
            Response data dictionary
        """
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        
        for attempt in range(retry_count):
            try:
                response = requests.post(
                    self.API_URL,
                    json=payload,
                    headers=self.headers,
                    timeout=30
                )
                
                # Handle 429 Rate Limit specifically with longer backoff
                if response.status_code == 429:
                    if attempt < retry_count - 1:
                        # Exponential backoff for rate limits: 5s, 10s, 20s, 40s
                        wait_time = 5 * (2 ** attempt)
                        logger.warning(f"Rate limit hit (429). Waiting {wait_time}s before retry {attempt + 2}/{retry_count}...")
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"Rate limit exceeded after {retry_count} attempts")
                        response.raise_for_status()
                
                response.raise_for_status()
                
                data = response.json()
                
                # Check for GraphQL errors
                if "errors" in data:
                    error_msg = "; ".join([e.get("message", str(e)) for e in data["errors"]])
                    raise Exception(f"GraphQL error: {error_msg}")
                
                return data.get("data", {})
                
            except requests.exceptions.HTTPError as e:
                # Don't retry non-rate-limit HTTP errors
                if hasattr(e.response, 'status_code') and e.response.status_code != 429:
                    logger.error(f"HTTP error {e.response.status_code}: {str(e)}")
                    raise
                # 429 errors are handled above, this shouldn't be reached
                raise
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"API request attempt {attempt + 1}/{retry_count} failed: {str(e)}")
                if attempt < retry_count - 1:
                    wait_time = 2 ** attempt
                    logger.info(f"Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Failed to execute query after {retry_count} attempts")
                    raise
    
    def create_board(self, board_name: str, board_kind: str = "public") -> str:
        """
        Create a new board.
        
        Args:
            board_name: Name of the board to create
            board_kind: Board visibility (public or private)
            
        Returns:
            Board ID
        """
        query = """
        mutation ($boardName: String!, $boardKind: BoardKind!) {
            create_board (board_name: $boardName, board_kind: $boardKind) {
                id
                name
            }
        }
        """
        
        variables = {
            "boardName": board_name,
            "boardKind": board_kind
        }
        
        logger.info(f"Creating board: {board_name}")
        result = self._execute_query(query, variables)
        board_id = result["create_board"]["id"]
        logger.info(f"Board created with ID: {board_id}")
        
        return board_id
    
    def create_group(self, board_id: str, group_name: str) -> str:
        """
        Create a group in a board.
        
        Args:
            board_id: ID of the board
            group_name: Name of the group
            
        Returns:
            Group ID
        """
        query = """
        mutation ($boardId: ID!, $groupName: String!) {
            create_group (board_id: $boardId, group_name: $groupName) {
                id
                title
            }
        }
        """
        
        variables = {
            "boardId": board_id,
            "groupName": group_name
        }
        
        logger.info(f"Creating group '{group_name}' in board {board_id}")
        result = self._execute_query(query, variables)
        group_id = result["create_group"]["id"]
        logger.info(f"Group created with ID: {group_id}")
        
        return group_id
    
    def create_status_column(self, board_id: str, title: str, labels: Dict[str, str]) -> str:
        """
        Create a status column with custom labels.
        
        Args:
            board_id: ID of the board
            title: Title of the status column
            labels: Dictionary mapping label indices to names (e.g., {"0": "High", "1": "Medium", "2": "Low"})
            
        Returns:
            Column ID
        """
        query = """
        mutation ($boardId: ID!, $title: String!, $columnType: ColumnType!) {
            create_column (board_id: $boardId, title: $title, column_type: $columnType) {
                id
                title
            }
        }
        """
        
        variables = {
            "boardId": board_id,
            "title": title,
            "columnType": "status"
        }
        
        logger.info(f"Creating status column '{title}' in board {board_id}")
        result = self._execute_query(query, variables)
        column_id = result["create_column"]["id"]
        
        # Update status labels
        self._update_status_labels(board_id, column_id, labels)
        
        return column_id
    
    def _update_status_labels(self, board_id: str, column_id: str, labels: Dict[str, str]):
        """
        Note: Using monday.com's default status labels for simplicity.
        Teams can rename labels in the UI:  
        - Index 0 (default: Working on it / Orange) → rename to "Done" (Green)
        - Index 1 (default: Done / Green) → rename to "In-Progress" (Amber)
        - Index 2 (default: Stuck / Red) → rename to "Required" (Red)
        """
        logger.info(f"Status column created with default monday.com labels. Desired labels: {labels}")
        # Skip custom label updates for POC - monday.com's change_column_metadata API requires complex settings format
        pass    
    def create_column(self, board_id: str, title: str, column_type: str, settings: Optional[Dict] = None) -> str:
        """
        Create a column in a board.
        
        Args:
            board_id: ID of the board
            title: Title of the column
            column_type: Type of column (text, numbers, long_text, date, status, etc.)
            settings: Optional settings for the column (e.g., status labels)
            
        Returns:
            Column ID
        """
        if settings:
            # For status columns with custom labels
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
                "title": title,
                "columnType": column_type,
                "defaults": json.dumps(settings)
            }
        else:
            query = """
            mutation ($boardId: ID!, $title: String!, $columnType: ColumnType!) {
                create_column (board_id: $boardId, title: $title, column_type: $columnType) {
                    id
                    title
                    type
                }
            }
            """
            variables = {
                "boardId": board_id,
                "title": title,
                "columnType": column_type
            }
        
        logger.info(f"Creating {column_type} column '{title}' in board {board_id}")
        result = self._execute_query(query, variables)
        column_id = result["create_column"]["id"]
        logger.info(f"Column created with ID: {column_id}")
        
        return column_id
    
    def create_item(self, board_id: str, group_id: str, item_name: str, 
                   column_values: Optional[Dict] = None) -> str:
        """
        Create an item in a board.
        
        Args:
            board_id: ID of the board
            group_id: ID of the group
            item_name: Name of the item
            column_values: Dictionary of column values (column_id: value)
            
        Returns:
            Item ID
        """
        query = """
        mutation ($boardId: ID!, $groupId: String!, $itemName: String!, $columnValues: JSON) {
            create_item (
                board_id: $boardId, 
                group_id: $groupId, 
                item_name: $itemName,
                column_values: $columnValues
            ) {
                id
                name
            }
        }
        """
        
        variables = {
            "boardId": board_id,
            "groupId": group_id,
            "itemName": item_name
        }
        
        if column_values:
            variables["columnValues"] = json.dumps(column_values)
        
        logger.info(f"Creating item '{item_name}' in group {group_id}")
        result = self._execute_query(query, variables)
        item_id = result["create_item"]["id"]
        logger.info(f"Item created with ID: {item_id}")
        
        return item_id
    
    def create_subitem(self, parent_item_id: str, subitem_name: str, 
                      column_values: Optional[Dict] = None) -> str:
        """
        Create a subitem under a parent item for audit trail documentation.
        
        Args:
            parent_item_id: ID of the parent item
            subitem_name: Name of the subitem
            column_values: Dictionary of column values (column_id: value)
            
        Returns:
            Subitem ID
        """
        query = """
        mutation ($parentItemId: ID!, $subitemName: String!, $columnValues: JSON) {
            create_subitem (
                parent_item_id: $parentItemId,
                item_name: $subitemName,
                column_values: $columnValues
            ) {
                id
                name
                board {
                    id
                }
            }
        }
        """
        
        variables = {
            "parentItemId": parent_item_id,
            "subitemName": subitem_name
        }
        
        if column_values:
            variables["columnValues"] = json.dumps(column_values)
        
        logger.info(f"Creating audit subitem '{subitem_name}' under parent {parent_item_id}")
        result = self._execute_query(query, variables)
        subitem_id = result["create_subitem"]["id"]
        logger.info(f"Audit subitem created with ID: {subitem_id}")
        
        return subitem_id
    
    def create_doc(self, item_id: str, doc_content: str) -> str:
        """
        Create a monday.com Doc and link it to an item.
        
        Args:
            item_id: ID of the item to attach doc to
            doc_content: Content of the doc (can include markdown)
            
        Returns:
            Doc ID or Update ID (fallback)
        """
        # monday.com Docs API requires workspace context
        # Try to get workspace_id from the item first
        try:
            # Query the item to get its board and workspace
            item_query = """
            query ($itemId: [ID!]) {
                items (ids: $itemId) {
                    board {
                        workspace {
                            id
                        }
                    }
                }
            }
            """
            result = self._execute_query(item_query, {"itemId": [str(item_id)]})
            
            if result.get("items") and len(result["items"]) > 0:
                workspace_id = result["items"][0]["board"]["workspace"]["id"]
                logger.info(f"Found workspace ID: {workspace_id} for item {item_id}")
                
                # Now create doc in workspace and link to item
                create_doc_query = """
                mutation ($workspaceId: ID!, $itemId: ID!) {
                    create_doc (
                        workspace_id: $workspaceId
                        location: {
                            item: $itemId
                        }
                    ) {
                        id
                        url
                    }
                }
                """
                
                doc_result = self._execute_query(create_doc_query, {
                    "workspaceId": str(workspace_id),
                    "itemId": str(item_id)
                })
                
                doc_id = doc_result["create_doc"]["id"]
                logger.info(f"✓ Doc created successfully: {doc_id}")
                
                # Add content via update since doc content API is separate
                self.create_update(item_id, f"📄 **Audit Trail Documentation**\n\n{doc_content}")
                return doc_id
            else:
                raise Exception("Could not find item details")
                
        except Exception as e:
            logger.debug(f"Workspace-based doc creation failed: {str(e)[:200]}")
            
            # Final fallback: Use create_update for content (proven reliable)
            logger.info(f"Using update for audit trail content (Doc API not accessible)")
            update_id = self.create_update(item_id, f"📄 **Audit Trail Documentation**\n\n{doc_content}")
            return update_id
    
    def create_update(self, item_id: str, body: str) -> str:
        """
        Create an update/note on an item (works for both items and subitems).
        
        Args:
            item_id: ID of the item to add the update to
            body: Text content for the update
            
        Returns:
            The created update's ID
        """
        query = """
        mutation ($itemId: ID!, $body: String!) {
            create_update (
                item_id: $itemId
                body: $body
            ) {
                id
            }
        }
        """
        
        variables = {
            "itemId": item_id,
            "body": body
        }
        
        logger.info(f"Creating update for item {item_id}")
        result = self._execute_query(query, variables)
        update_id = result["create_update"]["id"]
        logger.info(f"Update created with ID: {update_id}")
        
        return update_id
    
    def get_board_columns(self, board_id: str) -> List[Dict]:
        """
        Get all columns for a board.
        
        Args:
            board_id: ID of the board
            
        Returns:
            List of column dictionaries with id, title, and type
        """
        query = """
        query ($boardId: [ID!]) {
            boards (ids: $boardId) {
                columns {
                    id
                    title
                    type
                }
            }
        }
        """
        
        variables = {"boardId": [board_id]}
        
        logger.info(f"Fetching columns for board {board_id}")
        result = self._execute_query(query, variables)
        columns = result["boards"][0]["columns"]
        logger.info(f"Found {len(columns)} columns")
        
        return columns
    
    def delete_default_group(self, board_id: str):
        """
        Delete the default 'Topics' group that comes with new boards.
        
        Args:
            board_id: ID of the board
        """
        # First, get the groups
        query = """
        query ($boardId: [ID!]) {
            boards (ids: $boardId) {
                groups {
                    id
                    title
                }
            }
        }
        """
        
        result = self._execute_query(query, {"boardId": [board_id]})
        groups = result["boards"][0]["groups"]
        
        # Find and delete default groups
        for group in groups:
            if group["title"].lower() in ["topics", "group title"]:
                delete_query = """
                mutation ($boardId: ID!, $groupId: String!) {
                    delete_group (board_id: $boardId, group_id: $groupId) {
                        id
                    }
                }
                """
                
                logger.info(f"Deleting default group '{group['title']}'")
                self._execute_query(delete_query, {
                    "boardId": board_id,
                    "groupId": group["id"]
                })
    
    def query_board_items(self, board_id: str, group_id: Optional[str] = None) -> List[Dict]:
        """
        Query all items from a board with their column values.
        
        Args:
            board_id: ID of the board
            group_id: Optional group ID to filter items
            
        Returns:
            List of items with their column values
        """
        query = """
        query ($boardId: [ID!]) {
            boards (ids: $boardId) {
                groups {
                    id
                    title
                    items_page {
                        items {
                            id
                            name
                            group {
                                id
                                title
                            }
                            column_values {
                                id
                                text
                                value
                            }
                        }
                    }
                }
            }
        }
        """
        
        logger.info(f"Querying items from board {board_id}")
        result = self._execute_query(query, {"boardId": [board_id]})
        
        # Flatten items from all groups
        items = []
        for group in result["boards"][0]["groups"]:
            if group_id is None or group["id"] == group_id:
                group_items = group["items_page"]["items"]
                items.extend(group_items)
        
        logger.info(f"Found {len(items)} items")
        return items
    
    def update_item_column_value(self, board_id: str, item_id: str, 
                                 column_id: str, value: str) -> Dict:
        """
        Update a single column value for an item.
        
        Args:
            board_id: ID of the board
            item_id: ID of the item
            column_id: ID of the column to update
            value: New value (as string or JSON string for complex types)
            
        Returns:
            Updated item data
        """
        query = """
        mutation ($boardId: ID!, $itemId: ID!, $columnId: String!, $value: JSON!) {
            change_column_value (
                board_id: $boardId,
                item_id: $itemId,
                column_id: $columnId,
                value: $value
            ) {
                id
                name
            }
        }
        """
        
        variables = {
            "boardId": board_id,
            "itemId": item_id,
            "columnId": column_id,
            "value": json.dumps(value) if isinstance(value, dict) else f'"{value}"'
        }
        
        logger.info(f"Updating item {item_id}, column {column_id}")
        result = self._execute_query(query, variables)
        return result["change_column_value"]
    
    def get_board_groups(self, board_id: str) -> List[Dict]:
        """
        Get all groups from a board.
        
        Args:
            board_id: ID of the board
            
        Returns:
            List of groups with id and title
        """
        query = """
        query ($boardId: [ID!]) {
            boards (ids: $boardId) {
                groups {
                    id
                    title
                }
            }
        }
        """
        
        logger.info(f"Fetching groups for board {board_id}")
        result = self._execute_query(query, {"boardId": [board_id]})
        groups = result["boards"][0]["groups"]
        logger.info(f"Found {len(groups)} groups")
        
        return groups
    
    def add_file_to_column(self, item_id: str, column_id: str, file_content: str, file_name: str,
                           retry_count: int = 3) -> Dict:
        """
        Upload a file to a file column on a monday.com item (with versioning support).
        
        Args:
            item_id: ID of the item to attach the file to
            column_id: ID of the file column
            file_content: Content of the file (as string)
            file_name: Name of the file
            
        Returns:
            Response data with asset information
        """
        # monday.com file upload uses a different endpoint
        file_upload_url = "https://api.monday.com/v2/file"
        
        import io
        
        # GraphQL mutation to add file to column
        mutation = f'mutation($file: File!) {{ add_file_to_column(item_id: {item_id}, column_id: "{column_id}", file: $file) {{ id name url }} }}'
        
        data = {
            'query': mutation
        }
        
        headers = {
            "Authorization": self.api_token
        }
        
        logger.info(f"Uploading file '{file_name}' to column {column_id} on item {item_id}")
        
        for attempt in range(retry_count):
            # Rebuild multipart payload every attempt; streams are one-shot.
            files = {
                'variables[file]': (file_name, io.BytesIO(file_content.encode('utf-8')), 'text/plain')
            }

            response = requests.post(
                file_upload_url,
                headers=headers,
                data=data,
                files=files,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()

            if 'errors' in result:
                error_msg = result['errors'][0]['message'] if result['errors'] else 'Unknown error'
                if 'Complexity budget exhausted' in error_msg and attempt < retry_count - 1:
                    logger.warning(
                        f"File upload complexity budget exhausted. Retrying in 5s ({attempt + 2}/{retry_count})..."
                    )
                    time.sleep(5)
                    continue
                raise ValueError(f"GraphQL error: {error_msg}")

            logger.info("✓ File uploaded successfully to column")
            return result.get('data', {}).get('add_file_to_column', {})

        raise RuntimeError("File upload failed after retries")
