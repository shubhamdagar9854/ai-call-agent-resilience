import requests
from typing import Optional, Dict, Any
from ..core.exceptions import ServiceUnavailableError
import logging

logger = logging.getLogger(__name__)

class ElevenLabsService:
    def __init__(self, api_key: str, voice_id: Optional[str] = None):
        """
        Initialize ElevenLabs service.
        
        Args:
            api_key: ElevenLabs API key
            voice_id: Default voice ID to use
        """
        self.api_key = api_key
        self.voice_id = voice_id
        self.base_url = "https://api.elevenlabs.io/v1"
        self.session = requests.Session()
        self.session.headers.update({
            "xi-api-key": api_key,
            "Content-Type": "application/json"
        })
    
    def get_voices(self) -> Dict[str, Any]:
        """Get available voices from ElevenLabs."""
        try:
            response = self.session.get(f"{self.base_url}/voices")
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise ServiceUnavailableError("Invalid ElevenLabs API key")
            raise ServiceUnavailableError(f"ElevenLabs API error: {e}")
    
    def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        model_id: str = "eleven_monolingual_v1"
    ) -> bytes:
        """
        Convert text to speech.
        
        Args:
            text: Text to convert to speech
            voice_id: Voice ID to use (overrides default)
            model_id: Model ID for synthesis
            
        Returns:
            Audio data as bytes
        """
        voice_id = voice_id or self.voice_id
        if not voice_id:
            raise ValueError("Voice ID is required")
        
        try:
            url = f"{self.base_url}/text-to-speech/{voice_id}"
            data = {
                "text": text,
                "model_id": model_id
            }
            
            response = self.session.post(url, json=data)
            response.raise_for_status()
            return response.content
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise ServiceUnavailableError("Invalid ElevenLabs API key")
            raise ServiceUnavailableError(f"ElevenLabs TTS error: {e}")
    
    def set_voice(self, voice_id: str):
        """Set default voice ID."""
        self.voice_id = voice_id
        logger.info(f"ElevenLabs voice set to: {voice_id}")
