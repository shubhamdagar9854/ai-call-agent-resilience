"""
CRM service for customer relationship management.
"""

import requests
from typing import Optional, Dict, Any, List
from ..core.exceptions import ServiceUnavailableError
import logging

logger = logging.getLogger(__name__)


class CRMService:
    """
    Service for interacting with CRM systems.
    """
    
    def __init__(
        self,
        provider: str = "hubspot",
        api_key: str = "",
        base_url: Optional[str] = None
    ):
        """
        Initialize CRM service.
        
        Args:
            provider: CRM provider (hubspot, salesforce, custom)
            api_key: API key for the CRM
            base_url: Custom base URL
        """
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url or self._get_default_base_url()
        self.session = requests.Session()
        self._setup_headers()
    
    def _get_default_base_url(self) -> str:
        """Get default base URL for provider."""
        urls = {
            "hubspot": "https://api.hubapi.com",
            "salesforce": "https://yourinstance.salesforce.com",
            "custom": ""
        }
        return urls.get(self.provider, "")
    
    def _setup_headers(self):
        """Setup request headers based on provider."""
        if self.provider == "hubspot":
            self.session.headers.update({
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            })
        elif self.provider == "salesforce":
            self.session.headers.update({
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            })
    
    def create_contact(self, contact_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new contact in CRM.
        
        Args:
            contact_data: Contact information
            
        Returns:
            Created contact data
        """
        try:
            if self.provider == "hubspot":
                return self._hubspot_create_contact(contact_data)
            elif self.provider == "salesforce":
                return self._salesforce_create_contact(contact_data)
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise ServiceUnavailableError(f"Invalid {self.provider} API key")
            raise ServiceUnavailableError(f"{self.provider} CRM error: {e}")
    
    def _hubspot_create_contact(self, contact_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create contact in HubSpot."""
        url = f"{self.base_url}/crm/v3/objects/contacts"
        
        data = {
            "properties": contact_data
        }
        
        response = self.session.post(url, json=data)
        response.raise_for_status()
        return response.json()
    
    def _salesforce_create_contact(self, contact_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create contact in Salesforce."""
        url = f"{self.base_url}/services/data/v52.0/sobjects/Contact/"
        
        response = self.session.post(url, json=contact_data)
        response.raise_for_status()
        return response.json()
    
    def get_contact(self, contact_id: str) -> Dict[str, Any]:
        """
        Get contact by ID.
        
        Args:
            contact_id: Contact ID
            
        Returns:
            Contact data
        """
        try:
            if self.provider == "hubspot":
                url = f"{self.base_url}/crm/v3/objects/contacts/{contact_id}"
                response = self.session.get(url)
                response.raise_for_status()
                return response.json()
            else:
                raise ValueError(f"Get contact not implemented for {self.provider}")
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                return {}
            raise ServiceUnavailableError(f"{self.provider} CRM error: {e}")
    
    def update_contact(self, contact_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update contact information.
        
        Args:
            contact_id: Contact ID
            update_data: Data to update
            
        Returns:
            Updated contact data
        """
        try:
            if self.provider == "hubspot":
                url = f"{self.base_url}/crm/v3/objects/contacts/{contact_id}"
                data = {"properties": update_data}
                response = self.session.patch(url, json=data)
                response.raise_for_status()
                return response.json()
            else:
                raise ValueError(f"Update contact not implemented for {self.provider}")
                
        except requests.exceptions.HTTPError as e:
            raise ServiceUnavailableError(f"{self.provider} CRM error: {e}")
    
    def log_call(self, contact_id: str, call_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Log a call activity for a contact.
        
        Args:
            contact_id: Contact ID
            call_data: Call information
            
        Returns:
            Logged call data
        """
        # This would be implemented based on specific CRM requirements
        logger.info(f"Logging call for contact {contact_id}: {call_data}")
        return {"status": "logged", "contact_id": contact_id}