"""
Telegram alert service for sending notifications.
"""

import requests
from typing import Optional
from ..core.exceptions import ServiceUnavailableError
from ..core.retry import exponential_backoff_retry
from ..core.logger import logger


class TelegramAlertService:
    """
    Service for sending Telegram alerts.
    """
    
    def __init__(self, bot_token: str, chat_id: str):
        """
        Initialize Telegram alert service.
        
        Args:
            bot_token: Telegram bot token
            chat_id: Chat ID to send messages to
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
    
    @exponential_backoff_retry(max_attempts=3, exceptions=(requests.RequestException,))
    def send_alert(self, message: str, parse_mode: str = "HTML") -> bool:
        """
        Send alert message via Telegram.
        
        Args:
            message: Message to send
            parse_mode: Parse mode (HTML or Markdown)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.base_url}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode
            }
            
            response = requests.post(url, json=data, timeout=10)
            response.raise_for_status()
            
            logger.info("Telegram alert sent successfully")
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send Telegram alert: {e}")
            raise ServiceUnavailableError(f"Telegram API error: {e}")
    
    def send_error_alert(self, service_name: str, error_message: str, error_category: str):
        """
        Send formatted error alert.
        
        Args:
            service_name: Name of the service that failed
            error_message: Error message
            error_category: Category of error (transient/permanent)
        """
        message = f"""
🚨 <b>AI Call Agent Alert</b>

<b>Service:</b> {service_name}
<b>Error Category:</b> {error_category}
<b>Error Message:</b> {error_message}
<b>Timestamp:</b> {self._get_timestamp()}

Please investigate immediately.
        """.strip()
        
        self.send_alert(message)
    
    def send_circuit_breaker_alert(self, service_name: str, state: str):
        """
        Send circuit breaker state change alert.
        
        Args:
            service_name: Name of the service
            state: New circuit breaker state
        """
        message = f"""
⚡ <b>Circuit Breaker Alert</b>

<b>Service:</b> {service_name}
<b>New State:</b> {state.upper()}
<b>Timestamp:</b> {self._get_timestamp()}

Service is now {state}. Monitor closely.
        """.strip()
        
        self.send_alert(message)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp for alerts."""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")