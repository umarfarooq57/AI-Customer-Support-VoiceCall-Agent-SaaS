import httpx
from typing import Dict, Any, Optional
from app.config import settings
import structlog

logger = structlog.get_logger()

class ElevenLabsClient:
    def __init__(self):
        self.api_key = settings.elevenlabs_api_key
        self.base_url = "https://api.elevenlabs.io/v1"
        self.headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
    async def get_signed_url(self, agent_id: str) -> str:
        """Get a signed URL for a specific agent."""
        url = f"{self.base_url}/convai/conversation/get_signed_url?agent_id={agent_id}"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, headers=self.headers)
                response.raise_for_status()
                data = response.json()
                return data.get("signed_url")
            except httpx.HTTPStatusError as e:
                logger.error("elevenlabs_signed_url_error", status_code=e.response.status_code, response=e.response.text)
                raise
            except Exception as e:
                logger.exception("elevenlabs_client_error")
                raise

    _quota_exhausted = False

    async def generate_tts(self, text: str, voice_id: str = "21m00Tcm4TlvDq8ikWAM") -> bytes:
        """Generate Text-to-Speech audio using ElevenLabs. Falls back instantly if credits are finished."""
        if ElevenLabsClient._quota_exhausted:
            return b""

        if not self.api_key:
            return b""

        url = f"{self.base_url}/text-to-speech/{voice_id}?output_format=mp3_44100_128"
        payload = {
            "text": text,
            "model_id": "eleven_turbo_v2_5",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75
            }
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(url, json=payload, headers=self.headers)
                if response.status_code == 402:
                    logger.warning("elevenlabs_credits_exhausted_fallback_to_browser_tts")
                    ElevenLabsClient._quota_exhausted = True
                    return b""
                response.raise_for_status()
                return response.content
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 402:
                    ElevenLabsClient._quota_exhausted = True
                logger.warning("elevenlabs_tts_status_error", status=e.response.status_code)
                return b""
            except Exception as e:
                logger.warning("elevenlabs_tts_unavailable_using_browser_speech", error=str(e))
                return b""

