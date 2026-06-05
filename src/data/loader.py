"""
Data loader module for reading and validating client application data from CSV.
"""
import pandas as pd
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class DataLoader:
    """Loads and validates client application data from CSV files."""
    
    def __init__(self, csv_path: str):
        """
        Initialize the data loader.
        
        Args:
            csv_path: Path to the CSV file containing client applications
        """
        self.csv_path = csv_path
        
    def load_applications(self) -> List[Dict]:
        """
        Load client applications from CSV file.
        
        Returns:
            List of dictionaries, each representing a client application
            
        Raises:
            FileNotFoundError: If CSV file doesn't exist
            ValueError: If CSV has missing required columns
        """
        try:
            logger.info(f"Loading client applications from {self.csv_path}")
            df = pd.read_csv(self.csv_path)
            
            # Validate required columns
            required_columns = [
                'application_id', 'client_name', 'client_type', 
                'requested_services', 'estimated_aum', 'submission_date', 
                'status', 'description'
            ]
            
            missing_columns = set(required_columns) - set(df.columns)
            if missing_columns:
                raise ValueError(f"Missing required columns: {missing_columns}")
            
            # Convert DataFrame to list of dictionaries
            applications = df.to_dict('records')
            logger.info(f"Successfully loaded {len(applications)} applications")
            
            return applications
            
        except FileNotFoundError:
            logger.error(f"CSV file not found: {self.csv_path}")
            raise
        except Exception as e:
            logger.error(f"Error loading applications: {str(e)}")
            raise


def load_client_data(csv_path: str) -> List[Dict]:
    """
    Convenience function to load client data.
    
    Args:
        csv_path: Path to the CSV file
        
    Returns:
        List of client application dictionaries
    """
    loader = DataLoader(csv_path)
    return loader.load_applications()
