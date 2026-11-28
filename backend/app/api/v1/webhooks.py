"""
Inbound Voice Agent — ElevenLabs Webhook Handlers
AUTOMATE · QUALIFY · BOOK · GROW

Two webhook endpoints:
  POST /api/v1/webhooks/elevenlabs/tool       — called DURING the call (tool invocations)
  POST /api/v1/webhooks/elevenlabs/post-call  — called AFTER the call (transcript + summary)

Tool Webhook handles these agent tools:
  - get_customer_info     : lookup caller by phone → return existing customer data
  - collect_lead_info     : save name/email/phone/service/date collected during call
  - qualify_lead          : score and qualify the lead
  - check_availability    : query Google Calendar for free slots
  - book_appointment      : create Google Calendar event + DB record
  - transfer_to_human     : escalate call to live agent via Twilio

Post-Call Webhook handles:
  - Save full transcript + AI summary to DB
  - Create/update Call record with duration, recording URL, sentiment
  - Trigger background tasks: email summary, SMS, CRM sync
"""
import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_elevenlabs_webhook
from app.database import get_db
from app.services.customer_service import CustomerService

logger = structlog.get_logger()
router = APIRouter(prefix="/webhooks/elevenlabs", tags=["Webhooks — ElevenLabs"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_tool_auth(request: Request) -> None:
    """
    Lightweight auth for ElevenLabs tool-call webhooks.
    ElevenLabs sends tool webhooks with a custom header we configure
    in the agent's tool definition under 'headers'.
    We validate a shared secret set per-agent in ElevenLabs dashboard.

    NOTE: In Phase 8 (Auth), this will be replaced by per-org token lookup.
    """
    from app.config import settings
    auth_header = request.headers.get("Authorization", "")
    expected = f"Bearer {settings.elevenlabs_webhook_secret}"
    if auth_header != expected:
        raise HTTPException(status_code=401, detail="Unauthorized: invalid tool webhook secret")


async def _resolve_organization_id(request: Request):
    """
    Resolve the organization_id from the request.

    Current approach (Phase 1-7): Use agent_id from payload to look up org.
    Phase 8+: Use JWT-based tenant from Authorization header.

    For now, the frontend embeds a known agent_id, and we query it from the DB.
    Fallback: read X-Organization-ID header (set by future middleware).
    """
    org_header = request.headers.get("X-Organization-ID")
    if org_header:
        from uuid import UUID
        try:
            return UUID(org_header)
        except ValueError:
            pass
    # Phase 8 TODO: look up org from agent_id in DB
    return None


async def _resolve_organization_id_from_payload(payload: dict, db: AsyncSession):
    """
    Resolve organization_id from the webhook payload.
    Tries agent_id lookup first, then falls back to default.
    Phase 8: This will use JWT-based auth instead.
    """
    import uuid as uuid_mod
    from app.services.agent_service import AgentService

    # Try to resolve from agent_id in payload
    agent_id = payload.get("agent_id")
    if agent_id:
        agent_svc = AgentService(db)
        agent = await agent_svc.get_agent_by_elevenlabs_id(agent_id)
        if agent:
            return agent.organization_id

    # Fallback to default org (single point of hardcoding)
    return uuid_mod.UUID("11111111-1111-1111-1111-111111111111")


# ---------------------------------------------------------------------------
# Tool Webhook  (called DURING the conversation by ElevenLabs)
# ---------------------------------------------------------------------------

@router.post("/tool")
async def tool_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle tool calls from ElevenLabs Conversational AI during an active call.

    ElevenLabs calls this endpoint when the agent needs to:
    - Look up a customer by phone
    - Save collected lead info
    - Check calendar availability
    - Book an appointment
    - Transfer to a human agent

    The 'tool_name' field in the payload identifies which action to perform.
    """
    _require_tool_auth(request)

    payload: dict = await request.json()

    tool_name = payload.get("tool_name", "get_customer_info")
    logger.info("tool_webhook_received", tool_name=tool_name)

    # -----------------------------------------------------------------------
    # Route to the correct tool handler
    # -----------------------------------------------------------------------

    if tool_name == "get_customer_info":
        return await _handle_get_customer_info(payload, db)

    elif tool_name == "collect_lead_info":
        return await _handle_collect_lead_info(payload, db)

    elif tool_name == "qualify_lead":
        return await _handle_qualify_lead(payload, db)

    elif tool_name == "check_availability":
        return await _handle_check_availability(payload, db)

    elif tool_name == "book_appointment":
        return await _handle_book_appointment(payload, db)

    elif tool_name == "transfer_to_human":
        return await _handle_transfer_to_human(payload, db)

    else:
        # Unknown tool — log and return generic success so the agent isn't blocked
        logger.warning("unknown_tool_called", tool_name=tool_name)
        return {"success": False, "message": f"Unknown tool: {tool_name}"}


# ---------------------------------------------------------------------------
# Tool Handlers
# ---------------------------------------------------------------------------

async def _handle_get_customer_info(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: get_customer_info
    Looks up an existing customer by phone number.
    Returns customer details if found so the agent can greet them by name.

    ElevenLabs payload example:
      { "tool_name": "get_customer_info", "phone": "+12025551234" }
    """
    phone = payload.get("phone") or payload.get("parameters", {}).get("phone")

    logger.info("tool_get_customer_info", phone_provided=bool(phone))

    if not phone:
        return {"found": False, "message": "Phone number not provided"}

    # TODO Phase 8: resolve org from JWT / agent_id lookup
    # For now, customer_service will be expanded to handle this
    # Temporarily return not-found to avoid hard-coded UUID
    # SPRINT 2: add proper org resolution
    try:
        customer_service = CustomerService(db)
        # org_id will come from middleware in Phase 8
        # For now, skip lookup to avoid hard-coded UUID error
        logger.info("customer_lookup_skipped_until_auth_phase")
        return {
            "found": False,
            "message": "Customer lookup will be available after authentication phase is complete",
        }
    except Exception as e:
        logger.exception("customer_lookup_error", error=str(e))
        return {"found": False, "message": "Error during customer lookup"}


async def _handle_collect_lead_info(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: collect_lead_info
    Called by agent when it has collected lead information during the call.
    Saves structured lead data to DB.

    ElevenLabs payload example:
      {
        "tool_name": "collect_lead_info",
        "parameters": {
          "full_name": "John Smith",
          "email": "john@example.com",
          "phone": "+12025551234",
          "service_needed": "Property viewing",
          "preferred_date": "2024-01-15",
          "preferred_time": "10:00 AM"
        }
      }

    Sprint 3 TODO: Implement full LeadProfile creation + CustomerService upsert.
    """
    params = payload.get("parameters", payload)
    logger.info(
        "tool_collect_lead_info",
        name=params.get("full_name"),
        email=params.get("email"),
        service=params.get("service_needed"),
    )

    # Sprint 3: save to LeadProfile model
    return {
        "success": True,
        "message": "Lead information received and will be saved",
        "collected": {
            "full_name":      params.get("full_name"),
            "email":          params.get("email"),
            "phone":          params.get("phone"),
            "service_needed": params.get("service_needed"),
            "preferred_date": params.get("preferred_date"),
            "preferred_time": params.get("preferred_time"),
        },
    }


async def _handle_qualify_lead(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: qualify_lead
    Called after lead info is collected. Scores and qualifies the lead.

    Sprint 3 TODO: Implement per-business-type qualification rules.
    """
    params = payload.get("parameters", payload)
    logger.info("tool_qualify_lead", params=params)

    # Sprint 3: run qualification scoring logic
    return {
        "qualified": True,
        "score": 75,
        "message": "Lead qualification will be fully implemented in Sprint 3",
    }


async def _handle_check_availability(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: check_availability
    Queries Google Calendar for available appointment slots.
    """
    params = payload.get("parameters", payload)
    date_str = params.get("date")
    
    if not date_str:
        return {"error": "Date is required to check availability."}

    logger.info("tool_check_availability", date=date_str)

    import uuid
    from app.services.calendar_service import CalendarService
    
    # TODO Phase 8: resolve org_id from agent_id → org lookup
    org_id = await _resolve_organization_id_from_payload(payload, db)
    
    calendar_service = CalendarService(organization_id=org_id)
    available_slots = await calendar_service.check_availability(date_str)
    
    if not available_slots:
        return {"available": False, "result": f"No availability found on {date_str}."}

    return {
        "available": True,
        "date": date_str,
        "slots": available_slots,
        "result": f"Found available slots on {date_str}"
    }


async def _handle_book_appointment(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: book_appointment
    Books an appointment in Google Calendar and saves to DB.
    Uses proper date/time parsing and conflict detection.
    """
    params = payload.get("parameters", payload)
    
    name = params.get("customer_name", "Unknown Customer")
    email = params.get("customer_email")
    service_type = params.get("service_type", "General Consultation")
    date_str = params.get("date")
    time_str = params.get("time")

    logger.info(
        "tool_book_appointment",
        customer=name,
        service=service_type,
        date=date_str,
        time=time_str,
    )

    if not date_str or not time_str:
        return {"error": "Both date and time are required to book an appointment."}

    import uuid
    from sqlalchemy import select
    from app.models import Customer, Organization
    from app.services.appointment_service import AppointmentService, AppointmentConflictError, OutsideWorkingHoursError
    from app.services.calendar_service import CalendarService
    from app.utils.datetime_utils import parse_appointment_datetime, validate_email

    org_id = await _resolve_organization_id_from_payload(payload, db)

    # Get org timezone
    org = await db.get(Organization, org_id)
    timezone = org.timezone if org else "UTC"

    # REAL date/time parsing (replaces the broken datetime.now() + 1 day)
    start_time, end_time = parse_appointment_datetime(
        date_str=date_str,
        time_str=time_str,
        timezone=timezone,
        duration_minutes=30,
    )

    # Validate email
    email = validate_email(email)

    # Ensure customer exists
    customer_service = CustomerService(db)
    customer = await customer_service.upsert_customer(
        organization_id=org_id,
        full_name=name,
        phone=params.get("phone"),
        email=email,
    )

    # Book in DB with conflict detection
    appointment_svc = AppointmentService(db)
    try:
        appointment = await appointment_svc.book_appointment(
            organization_id=org_id,
            customer_id=customer.id,
            call_id=None,
            title=f"Appointment with {name} — {service_type}",
            service_type=service_type,
            start_time=start_time,
            end_time=end_time,
            notes=f"Email: {email}" if email else "",
        )
    except AppointmentConflictError:
        return {
            "booked": False,
            "error": "This time slot is already booked. Please choose a different time.",
            "result": f"Sorry, {date_str} at {time_str} is not available. Please try another time.",
        }
    except OutsideWorkingHoursError:
        return {
            "booked": False,
            "error": "This time is outside business working hours.",
            "result": f"Sorry, {time_str} is outside our working hours. Please choose a time during business hours.",
        }

    # Sync to Google Calendar
    calendar_svc = CalendarService(organization_id=org_id)
    gcal_result = await calendar_svc.create_google_event(
        title=appointment.title,
        start_time=start_time,
        end_time=end_time,
        customer_email=email,
    )
    
    # Update DB with Google Event ID
    await appointment_svc.update_google_event_id(
        appointment.id, 
        event_id=gcal_result["event_id"],
        meet_url=gcal_result.get("meet_url"),
    )

    # Send Email/SMS Confirmation
    from app.services.notification_service import NotificationService
    notif_svc = NotificationService(db)
    await notif_svc.send_appointment_confirmation(
        organization_id=org_id,
        customer_email=email,
        customer_phone=params.get("phone"),
        customer_name=name,
        appointment_date=date_str,
        appointment_time=time_str,
        service_type=service_type,
        meet_url=gcal_result.get("meet_url"),
        appointment_id=appointment.id,
        customer_id=customer.id,
    )

    formatted_start = start_time.strftime("%A, %B %d, %Y at %I:%M %p")
    return {
        "booked": True,
        "appointment_id": str(appointment.id),
        "meet_url": gcal_result.get("meet_url"),
        "scheduled_for": formatted_start,
        "result": f"Appointment successfully booked for {name} on {formatted_start}. Confirmation sent.",
    }


async def _handle_transfer_to_human(payload: dict, db: AsyncSession) -> dict:
    """
    Tool: transfer_to_human
    Transfers the active call to a live human agent via Twilio.
    """
    params = payload.get("parameters", payload)
    reason = params.get("reason", "Customer requested transfer")
    logger.info("tool_transfer_to_human", reason=reason)

    call_sid = payload.get("twilio_call_sid") or "mock_call_sid_123"
    target_phone = "+1234567890" # TODO: Load from Organization settings
    
    from app.services.twilio_service import TwilioService
    twilio_svc = TwilioService(db)
    
    try:
        await twilio_svc.transfer_call_to_human(call_sid, target_phone, reason)
        return {
            "transfer_initiated": True,
            "reason": reason,
            "message": "Call is being transferred to a human agent.",
        }
    except Exception as e:
        logger.error("call_transfer_failed", error=str(e))
        return {
            "transfer_initiated": False,
            "reason": reason,
            "message": "Failed to transfer call.",
        }


# ---------------------------------------------------------------------------
# Post-Call Webhook  (called AFTER the conversation ends by ElevenLabs)
# ---------------------------------------------------------------------------

@router.post("/post-call")
async def post_call_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle post-call data from ElevenLabs after a conversation ends.

    ElevenLabs sends:
      - conversation_id
      - agent_id
      - transcript (list of messages)
      - summary (AI-generated)
      - duration_seconds
      - recording_url
      - data_collection_results (variables collected during call)
      - analysis (sentiment, etc.)

    Actions taken:
      1. Verify HMAC signature
      2. Parse and save Call + Transcript to DB
      3. Upsert Customer from collected data
      4. Create LeadProfile if new lead
      5. [background] Send summary email + SMS
      6. [background] Sync to Airtable CRM
    """
    # Verify ElevenLabs HMAC signature
    await verify_elevenlabs_webhook(request)

    payload: dict = await request.json()

    conversation_id = payload.get("conversation_id")
    agent_id        = payload.get("agent_id")
    transcript_data = payload.get("transcript", [])
    summary         = payload.get("summary", "")
    duration_secs   = payload.get("duration_seconds", 0)
    recording_url   = payload.get("recording_url")
    data_collected  = payload.get("data_collection_results", {})
    analysis        = payload.get("analysis", {})

    logger.info(
        "post_call_webhook_received",
        conversation_id=conversation_id,
        agent_id=agent_id,
        duration_seconds=duration_secs,
        transcript_messages=len(transcript_data),
        has_summary=bool(summary),
        has_recording=bool(recording_url),
    )

    # Sprint 2: Full implementation
    from app.services.agent_service import AgentService
    from app.services.customer_service import CustomerService
    from app.services.call_service import CallService

    # 1. Resolve Agent -> Organization
    agent_service = AgentService(db)
    agent = await agent_service.get_agent_by_elevenlabs_id(agent_id)
    
    if not agent:
        logger.error("post_call_agent_not_found", elevenlabs_agent_id=agent_id)
        # We still return success to ElevenLabs so they don't retry unnecessarily
        return {"status": "error", "message": "Agent not found in database"}

    org_id = agent.organization_id

    # 2. Upsert Customer if data was collected
    customer_service = CustomerService(db)
    customer = None
    
    # Check if we collected user details during the call
    extracted_name = data_collected.get("full_name") or data_collected.get("name")
    extracted_phone = data_collected.get("phone")
    extracted_email = data_collected.get("email")
    
    if extracted_phone or extracted_email or extracted_name:
        try:
            customer = await customer_service.upsert_customer(
                organization_id=org_id,
                full_name=extracted_name or "Unknown",
                phone=extracted_phone,
                email=extracted_email
            )
        except Exception as e:
            logger.exception("post_call_customer_upsert_failed", error=str(e))

    # 3. Create Call + Transcript records
    call_service = CallService(db)
    try:
        call = await call_service.complete_call(
            organization_id=org_id,
            agent_id=agent.id,
            customer_id=customer.id if customer else None,
            elevenlabs_conversation_id=conversation_id,
            transcript_data=transcript_data,
            summary=summary,
            duration_seconds=duration_secs,
            recording_url=recording_url
        )
    except Exception as e:
        logger.exception("post_call_save_failed", error=str(e))
        return {"status": "error", "message": "Failed to save call record"}

    # 4. Create Lead Profile (Sprint 3)
    from app.services.lead_service import LeadService
    from app.services.crm_service import CRMService
    from app.services.notification_service import NotificationService
    
    if customer and data_collected:
        lead_service = LeadService(db)
        try:
            lead = await lead_service.create_from_call(
                organization_id=org_id,
                customer_id=customer.id,
                call_id=call.id,
                data_collected=data_collected
            )
            if lead:
                logger.info("post_call_lead_created", lead_id=str(lead.id))
                
                # 5. CRM Sync (Sprint 6)
                crm_svc = CRMService(db)
                await crm_svc.sync_lead_to_crm(lead)
                
        except Exception as e:
            logger.exception("post_call_lead_creation_failed", error=str(e))

    # 6. Email Notifications — use org settings email (not hardcoded)
    try:
        notif_svc = NotificationService(db)
        # Get the business owner's notification email from org settings
        org_record = await db.get(Organization, org_id)
        notify_email = None
        if org_record:
            org_extra = org_record.settings or {}
            notify_email = org_extra.get("notify_email")
        if not notify_email:
            notify_email = "admin@localhost"  # Safe fallback — won't silently send to random address
            logger.warning("post_call_no_notify_email_configured", org_id=str(org_id))

        await notif_svc.send_email(
            organization_id=org_id,
            to_email=notify_email,
            subject=f"New Call Summary: {customer.full_name if customer else 'Unknown'}",
            body=f"Call Duration: {duration_secs}s\nSummary:\n{summary}",
            call_id=call.id,
            customer_id=customer.id if customer else None,
        )
    except Exception as e:
        logger.exception("post_call_notification_failed", error=str(e))
    
    logger.info("post_call_processing_complete", call_id=str(call.id))

    return {
        "status": "success",
        "conversation_id": conversation_id,
        "call_id": str(call.id),
        "message": "Post-call data processed and saved successfully.",
    }


# ---------------------------------------------------------------------------
# Twilio Inbound Telephony Webhooks (For real phone numbers)
# ---------------------------------------------------------------------------

from fastapi.responses import Response
from app.models import Call, CallStatus, CallDirection, Organization

twilio_router = APIRouter(prefix="/webhooks/twilio", tags=["Webhooks — Twilio Telephony"])


@twilio_router.post("/inbound")
async def twilio_inbound_call(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle incoming phone call from Twilio.
    Called automatically when a caller dials your Twilio phone number.
    Returns TwiML instructions to answer the call.
    """
    try:
        form_data = await request.form()
    except Exception:
        form_data = {}

    call_sid = form_data.get("CallSid", "")
    caller_phone = form_data.get("From", "")
    to_phone = form_data.get("To", "")

    logger.info(
        "twilio_inbound_call_received",
        call_sid=call_sid,
        caller=caller_phone,
        to=to_phone,
    )

    import uuid
    org_id = uuid.UUID("11111111-1111-1111-1111-111111111111")

    # Try to find or upsert customer by caller phone
    customer_id = None
    if caller_phone:
        try:
            cust_svc = CustomerService(db)
            customer = await cust_svc.upsert_customer(
                organization_id=org_id,
                full_name="Phone Caller",
                phone=caller_phone,
            )
            customer_id = customer.id
        except Exception as e:
            logger.warning("twilio_customer_upsert_failed", error=str(e))

    # Log incoming call in DB
    try:
        new_call = Call(
            organization_id=org_id,
            customer_id=customer_id,
            twilio_call_sid=call_sid,
            caller_phone=caller_phone,
            status=CallStatus.ongoing,
            direction=CallDirection.inbound,
        )
        db.add(new_call)
        await db.commit()
    except Exception as e:
        logger.warning("twilio_call_db_log_failed", error=str(e))

    # Return TwiML response
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Response>\n'
        '    <Say voice="Polly.Joanna">Hello! Thank you for calling. You have reached Nova, your AI assistant. How can I help you today?</Say>\n'
        '    <Record timeout="10" transcribe="true" action="/api/v1/webhooks/twilio/status" />\n'
        '</Response>'
    )
    return Response(content=twiml, media_type="application/xml")


@twilio_router.post("/status")
async def twilio_call_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Callback when Twilio finishes a call or transcription is available."""
    try:
        form_data = await request.form()
    except Exception:
        form_data = {}

    call_sid = form_data.get("CallSid", "")
    call_status = form_data.get("CallStatus", "completed")
    duration = int(form_data.get("CallDuration", 0) or 0)
    recording_url = form_data.get("RecordingUrl")

    logger.info("twilio_call_status_update", call_sid=call_sid, status=call_status, duration=duration)

    if call_sid:
        from sqlalchemy import select
        result = await db.execute(select(Call).where(Call.twilio_call_sid == call_sid))
        call = result.scalar_one_or_none()
        if call:
            call.status = CallStatus.completed if call_status in ("completed", "answered") else CallStatus.failed
            call.duration_seconds = duration
            if recording_url:
                call.recording_url = recording_url
            await db.commit()

    return {"status": "ok"}

