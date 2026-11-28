from fastapi import APIRouter, HTTPException, Depends
from app.integrations.elevenlabs import ElevenLabsClient
import structlog

logger = structlog.get_logger()
router = APIRouter(prefix="/agents", tags=["Agents"])

def get_elevenlabs_client():
    return ElevenLabsClient()

@router.get("/{agent_id}/signed-url")
async def get_agent_signed_url(agent_id: str, client: ElevenLabsClient = Depends(get_elevenlabs_client)):
    """Generate a signed URL for a specific agent to be used by the frontend widget."""
    try:
        signed_url = await client.get_signed_url(agent_id)
        if not signed_url:
            raise HTTPException(status_code=400, detail="Failed to retrieve signed URL")
        return {"signed_url": signed_url}
    except Exception as e:
        logger.exception("get_signed_url_failed", agent_id=agent_id)
        raise HTTPException(status_code=500, detail="Internal server error generating signed URL")
