import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import Call, CallStatus, CallDirection, Transcript

logger = structlog.get_logger()

class CallService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def complete_call(
        self,
        organization_id: UUID,
        agent_id: UUID,
        customer_id: UUID | None,
        elevenlabs_conversation_id: str,
        transcript_data: list[dict],
        summary: str,
        duration_seconds: int,
        recording_url: str | None,
    ) -> Call:
        """
        Creates a Call record and bulk inserts its Transcript messages after a call finishes.
        """
        logger.info(
            "completing_call_record",
            conversation_id=elevenlabs_conversation_id,
            duration=duration_seconds,
        )

        # 1. Create the Call record
        call = Call(
            organization_id=organization_id,
            agent_id=agent_id,
            customer_id=customer_id,
            elevenlabs_conversation_id=elevenlabs_conversation_id,
            status=CallStatus.completed,
            direction=CallDirection.inbound, # Default for now
            duration_seconds=duration_seconds,
            recording_url=recording_url,
        )
        self.session.add(call)
        
        # We need to flush to get the call.id for transcripts
        await self.session.flush()

        # 2. Insert transcript record
        # Note: In our models, Transcript is 1:1 with Call and stores the entire transcript
        # as a JSONB array, along with the summary.
        transcript_record = Transcript(
            organization_id=organization_id,
            call_id=call.id,
            full_transcript=transcript_data,
            summary=summary,
        )
        self.session.add(transcript_record)

        await self.session.commit()
        await self.session.refresh(call)
        
        logger.info("call_record_completed_successfully", call_id=str(call.id))
        return call
