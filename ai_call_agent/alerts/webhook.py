"""
Webhook alert service for sending HTTP notifications.
"""

import requests
import json
from typing import Dict, Any, Optional
from ..core.exceptions import ServiceUnavailableError
from ..core.retry import exponential_backoff_retry
from ..core.logger import logger


class WebhookAlertService:
    """
    Service for sending webhook alerts via HTTP.
    """
    
    def __init__(self, webhook_url: str, headers: Optional[Dict[str, str]] = None):
        """
        Initialize webhook alert service.
        
        Args:
            webhook_url: URL to send webhook to
            headers: Additional headers to include
        """
        self.webhook_url = webhook_url
        self.headers = headers or {"Content-Type": "application/json"}
        self.session = requests.Session()
        self.session.headers.update(self.headers)
    
    @exponential_backoff_retry(max_attempts=3, exceptions=(requests.RequestException,))
    def send_alert(self, payload: Dict[str, Any]) -> bool:
        """
        Send alert via webhook.
        
        Args:
            payload: Alert payload to send
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.session.post(
                self.webhook_url,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            logger.info(f"Webhook alert sent to {self.webhook_url}")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send webhook alert: {e}")
            raise ServiceUnavailableError(f"Webhook error: {e}")
    
    def send_error_alert(
        self,
        service_name: str,
        error_message: str,
        error_category: str,
        severity: str = "high"
    ):
        """
        Send standardized error alert.
        
        Args:
            service_name: Name of the service that failed
            error_message: Error message
            error_category: Category of error
            severity: Alert severity (low, medium, high, critical)
        """
        payload = {
            "alert_type": "error",
            "service": service_name,
            "error_category": error_category,
            "error_message": error_message,
            "severity": severity,
            "timestamp": self._get_timestamp(),
            "source": "ai_call_agent"
        }
        
        self.send_alert(payload)
    
    def send_circuit_breaker_alert(
        self,
        service_name: str,
        old_state: str,
        new_state: str
    ):
        """
        Send circuit breaker state change alert.
        
        Args:
            service_name: Name of the service
            old_state: Previous circuit breaker state
            new_state: New circuit breaker state
        """
        payload = {
            "alert_type": "circuit_breaker",
            "service": service_name,
            "old_state": old_state,
            "new_state": new_state,
            "timestamp": self._get_timestamp(),
            "source": "ai_call_agent"
        }
        
        self.send_alert(payload)
    
    def send_health_check_alert(
        self,
        service_name: str,
        status: str,
        response_time: float
    ):
        """
        Send health check status alert.
        
        Args:
            service_name: Name of the service
            status: Health status
            response_time: Response time in seconds
        """
        payload = {
            "alert_type": "health_check",
            "service": service_name,
            "status": status,
            "response_time": response_time,
            "timestamp": self._get_timestamp(),
            "source": "ai_call_agent"
        }
        
        self.send_alert(payload)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp for alerts."""
        from datetime import datetime
        return datetime.now().isoformat()