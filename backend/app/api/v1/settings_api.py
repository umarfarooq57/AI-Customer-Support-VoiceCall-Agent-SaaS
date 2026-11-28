"""
Inbound Voice Agent — Settings API
AUTOMATE · QUALIFY · BOOK · GROW

Allows the frontend Settings page to fetch and save:
- Organization Profile (name, business type, support phone, timezone)
- AI Agent Configuration (name, greeting, instructions, language, voice)
- Twilio Telephony Settings (account sid, auth token, phone number, webhook url)
- Integrations (Gemini, ElevenLabs, Calendar, Resend, Airtable)
- Notification preferences
"""
import uuid
import structlog
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import Organization, BusinessType
from app.config import settings
from app.api.deps import get_current_org_id

logger = structlog.get_logger()
router = APIRouter(prefix="/settings", tags=["Settings"])


class SettingsPayload(BaseModel):
    # Profile
    company_name: str = "Acme Corp"
    business_type: str = "general"
    support_phone: str = "+1 (555) 123-4567"
    timezone: str = "UTC"

    # AI Agent
    agent_name: str = "Nova"
    welcome_greeting: str = "Hi there! Welcome. I am Nova, your virtual assistant. How can I help you today?"
    custom_instructions: str = ""
    language: str = "en"
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"

    # Twilio Telephony (Tomorrow's phone number configuration)
    twilio_phone_number: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_webhook_url: str = ""

    # Integrations API Keys
    gemini_api_key: str = ""
    elevenlabs_api_key: str = ""
    google_client_id: str = ""
    resend_api_key: str = ""
    airtable_api_key: str = ""
    airtable_base_id: str = ""

    # Notifications
    notify_email: str = "admin@acmecorp.com"
    notify_on_call_summary: bool = True
    notify_on_lead_qualified: bool = True
    notify_on_appointment_booked: bool = True
    notify_sms_high_priority: bool = False


@router.get("")
async def get_settings(
    request: Request,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve all current organization and voice agent settings."""
    org = await db.get(Organization, org_id)
    
    # Auto-generate inbound Twilio webhook URL based on current host
    host_header = request.headers.get("host", "localhost:8000")
    scheme = "https" if "https" in request.headers.get("x-forwarded-proto", "") else "http"
    inbound_webhook_url = f"{scheme}://{host_header}/api/v1/webhooks/twilio/inbound"

    extra = org.settings or {} if org else {}

    return {
        # Profile
        "company_name": org.name if org else "Acme Corp",
        "business_type": org.business_type.value if (org and org.business_type) else "general",
        "support_phone": (org.transfer_phone_number or "+1 (555) 123-4567") if org else "+1 (555) 123-4567",
        "timezone": org.timezone if org else "UTC",

        # AI Agent
        "agent_name": extra.get("agent_name", "Nova"),
        "welcome_greeting": extra.get("welcome_greeting", "Hi there! Welcome. I am Nova, your virtual assistant. How can I help you today?"),
        "custom_instructions": extra.get("custom_instructions", ""),
        "language": extra.get("language", "en"),
        "elevenlabs_voice_id": extra.get("elevenlabs_voice_id", "21m00Tcm4TlvDq8ikWAM"),

        # Twilio Telephony
        "twilio_phone_number": (org.twilio_phone_number or settings.twilio_phone_number) if org else settings.twilio_phone_number,
        "twilio_account_sid": settings.twilio_account_sid,
        "twilio_auth_token": "••••••••••••" if settings.twilio_auth_token else "",
        "twilio_webhook_url": inbound_webhook_url,

        # API Keys & Integrations
        "gemini_api_key": "••••••••••••" if settings.gemini_api_key else "",
        "elevenlabs_api_key": "••••••••••••" if settings.elevenlabs_api_key else "",
        "google_client_id": settings.google_client_id,
        "resend_api_key": "••••••••••••" if settings.resend_api_key else "",
        "airtable_api_key": "••••••••••••" if settings.airtable_api_key else "",
        "airtable_base_id": settings.airtable_base_id,

        # Notifications
        "notify_email": extra.get("notify_email", "admin@acmecorp.com"),
        "notify_on_call_summary": extra.get("notify_on_call_summary", True),
        "notify_on_lead_qualified": extra.get("notify_on_lead_qualified", True),
        "notify_on_appointment_booked": extra.get("notify_on_appointment_booked", True),
        "notify_sms_high_priority": extra.get("notify_sms_high_priority", False),
    }


@router.put("")
async def update_settings(
    payload: SettingsPayload,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Save updated settings to the organization in PostgreSQL."""
    org = await db.get(Organization, org_id)
    if not org:
        org = Organization(
            id=org_id,
            name=payload.company_name,
            business_type=BusinessType(payload.business_type) if payload.business_type in BusinessType._value2member_map_ else BusinessType.general,
            timezone=payload.timezone,
            transfer_phone_number=payload.support_phone,
            twilio_phone_number=payload.twilio_phone_number,
            settings={},
        )
        db.add(org)

    # Update basic profile
    org.name = payload.company_name
    if payload.business_type in BusinessType._value2member_map_:
        org.business_type = BusinessType(payload.business_type)
    org.timezone = payload.timezone
    org.transfer_phone_number = payload.support_phone
    if payload.twilio_phone_number:
        org.twilio_phone_number = payload.twilio_phone_number
        settings.twilio_phone_number = payload.twilio_phone_number

    # Update API keys in memory if real keys (not masked dots) provided
    if payload.twilio_account_sid and not payload.twilio_account_sid.startswith("••"):
        settings.twilio_account_sid = payload.twilio_account_sid
    if payload.twilio_auth_token and not payload.twilio_auth_token.startswith("••"):
        settings.twilio_auth_token = payload.twilio_auth_token
    if payload.gemini_api_key and not payload.gemini_api_key.startswith("••"):
        settings.gemini_api_key = payload.gemini_api_key
    if payload.elevenlabs_api_key and not payload.elevenlabs_api_key.startswith("••"):
        settings.elevenlabs_api_key = payload.elevenlabs_api_key
    if payload.resend_api_key and not payload.resend_api_key.startswith("••"):
        settings.resend_api_key = payload.resend_api_key
    if payload.airtable_api_key and not payload.airtable_api_key.startswith("••"):
        settings.airtable_api_key = payload.airtable_api_key
    if payload.airtable_base_id:
        settings.airtable_base_id = payload.airtable_base_id

    # Store extra settings in JSONB
    existing = org.settings or {}
    existing.update({
        "agent_name": payload.agent_name,
        "welcome_greeting": payload.welcome_greeting,
        "custom_instructions": payload.custom_instructions,
        "language": payload.language,
        "elevenlabs_voice_id": payload.elevenlabs_voice_id,
        "notify_email": payload.notify_email,
        "notify_on_call_summary": payload.notify_on_call_summary,
        "notify_on_lead_qualified": payload.notify_on_lead_qualified,
        "notify_on_appointment_booked": payload.notify_on_appointment_booked,
        "notify_sms_high_priority": payload.notify_sms_high_priority,
    })
    org.settings = existing

    await db.commit()
    logger.info("settings_updated_successfully", org_id=str(org_id))

    return {"status": "success", "message": "Settings successfully saved to database."}

    return {"status": "success", "message": "Settings successfully saved to database."}
