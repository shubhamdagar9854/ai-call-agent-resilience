"""
Google Sheets logging for error tracking and observability.
"""

import json
import time
from typing import Dict, Any, List, Optional
from datetime import datetime
from .exceptions import ServiceUnavailableError, ConfigurationError
from .retry import exponential_backoff_retry
from .logger import logger

try:
    import gspread
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import Request
    GOOGLE_SHEETS_AVAILABLE = True
except ImportError:
    GOOGLE_SHEETS_AVAILABLE = False


class GoogleSheetsLogger:
    """
    Service for logging errors and events to Google Sheets.
    """
    
    def __init__(
        self,
        credentials_file: str,
        spreadsheet_id: str,
        worksheet_name: str = "Error Logs",
        columns: Optional[List[str]] = None
    ):
        """
        Initialize Google Sheets logger.
        
        Args:
            credentials_file: Path to Google Sheets credentials JSON file
            spreadsheet_id: Google Sheets spreadsheet ID
            worksheet_name: Name of the worksheet to log to
            columns: List of column names for the worksheet
        """
        if not GOOGLE_SHEETS_AVAILABLE:
            raise ConfigurationError(
                "Google Sheets libraries not available. Install: pip install gspread google-auth"
            )
        
        self.credentials_file = credentials_file
        self.spreadsheet_id = spreadsheet_id
        self.worksheet_name = worksheet_name
        self.columns = columns or [
            "timestamp",
            "service_name", 
            "error_category",
            "error_message",
            "retry_count",
            "circuit_breaker_state",
            "severity"
        ]
        
        self._client = None
        self._spreadsheet = None
        self._worksheet = None
    
    def _initialize_client(self):
        """Initialize Google Sheets client."""
        if self._client is not None:
            return
        
        try:
            scopes = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]
            
            creds = Credentials.from_service_account_file(
                self.credentials_file, scopes=scopes
            )
            
            self._client = gspread.authorize(creds)
            self._spreadsheet = self._client.open_by_key(self.spreadsheet_id)
            
            # Try to get worksheet, create if it doesn't exist
            try:
                self._worksheet = self._spreadsheet.worksheet(self.worksheet_name)
            except gspread.WorksheetNotFound:
                self._worksheet = self._spreadsheet.add_worksheet(
                    title=self.worksheet_name,
                    rows="1000",
                    cols=len(self.columns)
                )
                # Add header row
                self._worksheet.append_row(self.columns)
            
            logger.info(f"Google Sheets logger initialized for worksheet: {self.worksheet_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Google Sheets client: {e}")
            raise ServiceUnavailableError(f"Google Sheets initialization error: {e}")
    
    @exponential_backoff_retry(max_attempts=3, exceptions=(Exception,))
    def log_error(
        self,
        service_name: str,
        error_category: str,
        error_message: str,
        retry_count: int = 0,
        circuit_breaker_state: str = "unknown",
        severity: str = "medium"
    ):
        """
        Log error to Google Sheets.
        
        Args:
            service_name: Name of the service that failed
            error_category: Category of error (transient/permanent)
            error_message: Error message
            retry_count: Number of retry attempts
            circuit_breaker_state: Current circuit breaker state
            severity: Error severity (low, medium, high, critical)
        """
        try:
            self._initialize_client()
            
            row_data = {
                "timestamp": datetime.now().isoformat(),
                "service_name": service_name,
                "error_category": error_category,
                "error_message": error_message,
                "retry_count": retry_count,
                "circuit_breaker_state": circuit_breaker_state,
                "severity": severity
            }
            
            # Convert to row order based on columns
            row = [row_data.get(col, "") for col in self.columns]
            
            self._worksheet.append_row(row)
            logger.info(f"Error logged to Google Sheets for service: {service_name}")
            
        except Exception as e:
            logger.error(f"Failed to log error to Google Sheets: {e}")
            # Don't raise here to avoid cascading failures
    
    @exponential_backoff_retry(max_attempts=3, exceptions=(Exception,))
    def log_event(
        self,
        event_type: str,
        service_name: str,
        message: str,
        **kwargs
    ):
        """
        Log general event to Google Sheets.
        
        Args:
            event_type: Type of event (circuit_breaker, health_check, etc.)
            service_name: Name of the service
            message: Event message
            **kwargs: Additional event data
        """
        try:
            self._initialize_client()
            
            row_data = {
                "timestamp": datetime.now().isoformat(),
                "service_name": service_name,
                "error_category": event_type,
                "error_message": message,
                "retry_count": kwargs.get("retry_count", ""),
                "circuit_breaker_state": kwargs.get("circuit_breaker_state", ""),
                "severity": kwargs.get("severity", "info")
            }
            
            row = [row_data.get(col, "") for col in self.columns]
            self._worksheet.append_row(row)
            logger.info(f"Event logged to Google Sheets: {event_type}")
            
        except Exception as e:
            logger.error(f"Failed to log event to Google Sheets: {e}")
    
    def get_recent_errors(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get recent errors from Google Sheets.
        
        Args:
            limit: Maximum number of rows to retrieve
            
        Returns:
            List of error dictionaries
        """
        try:
            self._initialize_client()
            
            rows = self._worksheet.get_all_values()
            if len(rows) <= 1:  # Only header row
                return []
            
            # Skip header row and get last 'limit' rows
            data_rows = rows[1:]
            if len(data_rows) > limit:
                data_rows = data_rows[-limit:]
            
            errors = []
            for row in data_rows:
                if len(row) >= len(self.columns):
                    error_dict = dict(zip(self.columns, row))
                    errors.append(error_dict)
            
            return errors
            
        except Exception as e:
            logger.error(f"Failed to retrieve errors from Google Sheets: {e}")
            return []
    
    def clear_old_logs(self, days_to_keep: int = 30):
        """
        Clear old logs from Google Sheets.
        
        Args:
            days_to_keep: Number of days to keep logs
        """
        try:
            self._initialize_client()
            
            cutoff_date = datetime.now().timestamp() - (days_to_keep * 24 * 3600)
            
            rows = self._worksheet.get_all_values()
            if len(rows) <= 1:
                return
            
            rows_to_keep = [rows[0]]  # Keep header row
            
            for row in rows[1:]:
                if len(row) > 0:
                    try:
                        timestamp_str = row[0]
                        timestamp = datetime.fromisoformat(timestamp_str).timestamp()
                        if timestamp >= cutoff_date:
                            rows_to_keep.append(row)
                    except (ValueError, IndexError):
                        continue
            
            # Clear worksheet and re-write kept rows
            self._worksheet.clear()
            self._worksheet.append_rows(rows_to_keep)
            
            logger.info(f"Cleared old logs, kept {len(rows_to_keep) - 1} error rows")
            
        except Exception as e:
            logger.error(f"Failed to clear old logs from Google Sheets: {e}")
