"""
Inbound Voice Agent — Twilio Telephony Service
AUTOMATE · QUALIFY · BOOK · GROW

Handles Twilio call routing, live human agent call transfers,
and TwiML response generation.
"""
from typing import Optional
from uuid import UUID
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.models import Organization, Call

logger = structlog.get_logger()


class TwilioService:
    """
    Handles Twilio telephony operations:
    - Live call redirection / human agent transfer via Twilio REST API
    - TwiML generation for transfer and queueing
    - Organization-level Twilio credentials or fallback to global settings
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _get_org_twilio_credentials(self, org_id: Optional[UUID] = None) -> tuple[str, str, str]:
        """
        Retrieves Twilio Account SID, Auth Token, and caller number for the organization.
        Falls back to global environment settings if org-specific credentials aren't set.
        """
        account_sid = settings.twilio_account_sid
        auth_token = settings.twilio_auth_token
        phone_number = settings.twilio_phone_number

        if org_id:
            try:
                result = await self.session.execute(
                    select(Organization).where(Organization.id == org_id)
                )
                org = result.scalar_one_or_none()
                if org:
                    # Check if organization has specific credentials
                    if getattr(org, "twilio_account_sid", None):
                        account_sid = org.twilio_account_sid
                    if getattr(org, "twilio_auth_token", None):
                        auth_token = org.twilio_auth_token
                    if getattr(org, "twilio_phone_number", None):
                        phone_number = org.twilio_phone_number
            except Exception as e:
                logger.warning("org_twilio_credentials_fetch_failed", org_id=str(org_id), error=str(e))

        return account_sid, auth_token, phone_number

    async def transfer_call_to_human(
        self,
        call_sid: str,
        target_phone_number: str,
        reason: str = "",
        org_id: Optional[UUID] = None,
    ) -> bool:
        """
        Uses the Twilio REST API to intercept an active in-progress call and redirect
        it to a human agent using TwiML <Dial>.

        If Twilio credentials are not configured (e.g. development/demo mode),
        logs the transfer cleanly and flags the call record in the database.
        """
        logger.info(
            "transferring_call_to_human_initiated",
            call_sid=call_sid,
            target=target_phone_number,
            reason=reason,
            org_id=str(org_id) if org_id else None,
        )

        account_sid, auth_token, caller_id = await self._get_org_twilio_credentials(org_id)

        # Update the call in DB if it exists
        try:
            call_result = await self.session.execute(
                select(Call).where(Call.elevenlabs_conversation_id == call_sid)
            )
            call_record = call_result.scalar_one_or_none()
            if call_record:
                call_record.status = "transferred"
                call_record.notes = (call_record.notes or "") + f"\nTransferred to human ({target_phone_number}). Reason: {reason}"
                await self.session.commit()
        except Exception as db_err:
            logger.warning("call_status_update_failed", error=str(db_err))

        if not account_sid or not auth_token:
            logger.warning(
                "twilio_credentials_missing_fallback",
                msg="Twilio credentials not configured. Simulating human transfer.",
                call_sid=call_sid,
                target=target_phone_number,
            )
            return True

        try:
            from twilio.rest import Client

            client = Client(account_sid, auth_token)

            # Build TwiML to announce transfer and dial human agent
            twiml = (
                f"<Response>"
                f"<Say>Please hold while we connect you to our support team.</Say>"
                f"<Dial callerId='{caller_id or target_phone_number}'>{target_phone_number}</Dial>"
                f"</Response>"
            )

            # Update live call with new TwiML instructions
            updated_call = client.calls(call_sid).update(twiml=twiml)
            logger.info("twilio_call_transferred_successfully", call_sid=call_sid, status=updated_call.status)
            return True

        except Exception as e:
            logger.error("twilio_transfer_failed", call_sid=call_sid, error=str(e))
            return False
