"""
LLM service for language model interactions.
"""

import requests
import json
from typing import Optional, Dict, Any, List
from ..core.exceptions import ServiceUnavailableError
import logging

logger = logging.getLogger(__name__)


class LLMService:
    """
    Service for interacting with Language Model APIs.
    """
    
    def __init__(
        self,
        provider: str = "openai",
        api_key: str = "",
        model: str = "gpt-3.5-turbo",
        base_url: Optional[str] = None
    ):
        """
        Initialize LLM service.
        
        Args:
            provider: LLM provider (openai, anthropic, custom)
            api_key: API key for the provider
            model: Model name to use
            base_url: Custom base URL (for custom endpoints)
        """
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = base_url or self._get_default_base_url()
        self.session = requests.Session()
        self._setup_headers()
    
    def _get_default_base_url(self) -> str:
        """Get default base URL for provider."""
        urls = {
            "openai": "https://api.openai.com/v1",
            "anthropic": "https://api.anthropic.com/v1",
            "custom": ""
        }
        return urls.get(self.provider, "")
    
    def _setup_headers(self):
        """Setup request headers based on provider."""
        if self.provider == "openai":
            self.session.headers.update({
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            })
        elif self.provider == "anthropic":
            self.session.headers.update({
                "x-api-key": self.api_key,
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01"
            })
    
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate chat completion.
        
        Args:
            messages: List of message dictionaries
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Returns:
            Response from LLM API
        """
        try:
            if self.provider == "openai":
                return self._openai_chat_completion(messages, temperature, max_tokens)
            elif self.provider == "anthropic":
                return self._anthropic_chat_completion(messages, temperature, max_tokens)
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise ServiceUnavailableError(f"Invalid {self.provider} API key")
            raise ServiceUnavailableError(f"{self.provider} API error: {e}")
    
    def _openai_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: Optional[int]
    ) -> Dict[str, Any]:
        """OpenAI chat completion."""
        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature
        }
        
        if max_tokens:
            data["max_tokens"] = max_tokens
        
        response = self.session.post(f"{self.base_url}/chat/completions", json=data)
        response.raise_for_status()
        return response.json()
    
    def _anthropic_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: Optional[int]
    ) -> Dict[str, Any]:
        """Anthropic chat completion."""
        # Convert messages to Anthropic format
        if messages and messages[0].get("role") == "system":
            system_message = messages[0]["content"]
            messages = messages[1:]
        else:
            system_message = ""
        
        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens or 1000
        }
        
        if system_message:
            data["system"] = system_message
        
        response = self.session.post(f"{self.base_url}/messages", json=data)
        response.raise_for_status()
        return response.json()
    
    def generate_response(self, prompt: str, context: Optional[str] = None) -> str:
        """
        Generate a simple response from a prompt.
        
        Args:
            prompt: Input prompt
            context: Optional context to include
            
        Returns:
            Generated text response
        """
        messages = []
        
        if context:
            messages.append({"role": "system", "content": context})
        
        messages.append({"role": "user", "content": prompt})
        
        response = self.chat_completion(messages)
        
        if self.provider == "openai":
            return response["choices"][0]["message"]["content"]
        elif self.provider == "anthropic":
            return response["content"][0]["text"]
        
        return ""