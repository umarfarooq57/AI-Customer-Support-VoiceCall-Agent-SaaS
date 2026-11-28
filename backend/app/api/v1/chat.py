"""
Inbound Voice Agent — Browser Chat / Voice Assistant API
AUTOMATE · QUALIFY · BOOK · GROW

Replaces the Twilio + ElevenLabs phone flow with a browser-based
voice assistant powered by Gemini AI.

Endpoints:
  POST /api/v1/chat/start       — Start a new conversation session
  POST /api/v1/chat/message     — Send a message, get AI response + tool results
  POST /api/v1/chat/end         — End session, save transcript & create call record
  GET  /api/v1/chat/sessions    — List recent chat sessions
"""
import uuid
import datetime
import structlog
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.integrations.gemini import GeminiChatEngine
from app.services.customer_service import CustomerService
from app.services.lead_service import LeadService
from app.services.call_service import CallService
from app.services.appointment_service import AppointmentService
from app.services.calendar_service import CalendarService
from app.services.notification_service import NotificationService
from app.services.crm_service import CRMService

logger = structlog.get_logger()
router = APIRouter(prefix="/chat", tags=["Chat — Voice Assistant"])


# ---------------------------------------------------------------------------
# In-memory session store (production: use Redis)
# ---------------------------------------------------------------------------
_active_sessions: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------------------------

class StartSessionRequest(BaseModel):
    """Start a new chat session."""
    agent_name: str = "Nova"
    business_name: str = "Your Business"
    business_type: str = "general"
    language: str = "en"


class StartSessionResponse(BaseModel):
    session_id: str
    greeting: str
    agent_name: str
    audio_base64: str | None = None


class ChatMessageRequest(BaseModel):
    session_id: str
    message: str


class ToolCallResult(BaseModel):
    name: str
    args: dict = {}
    result: dict = {}


class ChatMessageResponse(BaseModel):
    session_id: str
    response: str
    audio_base64: str | None = None
    tool_calls: list[ToolCallResult] = []
    is_transfer_requested: bool = False


class EndSessionRequest(BaseModel):
    session_id: str


class EndSessionResponse(BaseModel):
    session_id: str
    call_id: str | None = None
    summary: str
    duration_seconds: int
    lead_created: bool = False
    appointment_booked: bool = False


# ---------------------------------------------------------------------------
# Helper: get org_id (same hardcoded approach as dashboard.py for now)
# ---------------------------------------------------------------------------

def _get_org_id() -> uuid.UUID:
    return uuid.UUID("11111111-1111-1111-1111-111111111111")


# ---------------------------------------------------------------------------
# Tool Executor — bridges Gemini function calls to existing services
# ---------------------------------------------------------------------------

async def _execute_tool(
    tool_name: str,
    args: dict,
    db: AsyncSession,
    session_data: dict,
) -> dict:
    """
    Execute a tool call from Gemini.
    Routes to the exact same service logic that ElevenLabs webhooks used.
    """
    org_id = _get_org_id()

    # ---------------------------------------------------------------
    # get_customer_info
    # ---------------------------------------------------------------
    if tool_name == "get_customer_info":
        phone = args.get("phone")
        if not phone:
            return {"found": False, "message": "Phone number not provided"}

        customer_service = CustomerService(db)
        customer = await customer_service.get_customer_by_phone(phone, org_id)

        if customer:
            return {
                "found": True,
                "customer_name": customer.full_name,
                "email": customer.email,
                "phone": customer.phone,
            }
        return {"found": False, "message": "Customer not found. This appears to be a new caller."}

    # ---------------------------------------------------------------
    # collect_lead_info
    # ---------------------------------------------------------------
    elif tool_name == "collect_lead_info":
        # Store collected data in session for later use
        session_data["collected_lead_data"] = {
            "full_name": args.get("full_name"),
            "email": args.get("email"),
            "phone": args.get("phone"),
            "service_needed": args.get("service_needed"),
            "preferred_date": args.get("preferred_date"),
            "preferred_time": args.get("preferred_time"),
        }
        return {
            "success": True,
            "message": "Lead information has been saved successfully.",
            "collected": session_data["collected_lead_data"],
        }

    # ---------------------------------------------------------------
    # qualify_lead
    # ---------------------------------------------------------------
    elif tool_name == "qualify_lead":
        data = session_data.get("collected_lead_data", args)
        score = 0
        if data.get("full_name"): score += 10
        if data.get("phone"): score += 30
        if data.get("email"): score += 20
        if data.get("service_needed"): score += 30
        if data.get("preferred_date") or data.get("preferred_time"): score += 10

        is_qualified = score >= 50
        session_data["lead_qualified"] = is_qualified
        session_data["lead_score"] = score

        return {
            "qualified": is_qualified,
            "score": score,
            "status": "qualified" if is_qualified else "needs_more_info",
            "message": f"Lead scored {score}/100. {'Qualified!' if is_qualified else 'Needs more information.'}",
        }

    # ---------------------------------------------------------------
    # check_availability
    # ---------------------------------------------------------------
    elif tool_name == "check_availability":
        date_str = args.get("date")
        if not date_str:
            return {"error": "Date is required to check availability."}

        calendar_service = CalendarService(organization_id=org_id)
        slots = await calendar_service.check_availability(date_str)

        if not slots:
            return {"available": False, "message": f"No availability found on {date_str}."}
        return {
            "available": True,
            "date": date_str,
            "slots": slots,
            "message": f"Available slots on {date_str}: {', '.join(slots)}",
        }

    # ---------------------------------------------------------------
    # book_appointment
    # ---------------------------------------------------------------
    elif tool_name == "book_appointment":
        name = args.get("customer_name", "Unknown Customer")
        email = args.get("customer_email")
        service_type = args.get("service_type", "General Consultation")
        date_str = args.get("date")
        time_str = args.get("time")

        if not date_str or not time_str:
            return {"error": "Both date and time are required to book."}

        # REAL date/time parsing (replaces broken datetime.now() + 1 day)
        from app.utils.datetime_utils import parse_appointment_datetime, validate_email
        from app.services.appointment_service import AppointmentConflictError, OutsideWorkingHoursError
        from app.models import Organization

        # Get org timezone
        org = await db.get(Organization, org_id)
        timezone = org.timezone if org else "UTC"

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
            phone=args.get("phone") or session_data.get("collected_lead_data", {}).get("phone"),
            email=email,
        )

        # Book in DB with conflict detection
        appt_service = AppointmentService(db)
        try:
            appointment = await appt_service.book_appointment(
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
                "message": f"Sorry, {date_str} at {time_str} is not available. Please try another time.",
            }
        except OutsideWorkingHoursError:
            return {
                "booked": False,
                "error": "This time is outside business working hours.",
                "message": f"Sorry, {time_str} is outside our working hours. Please choose a time during business hours.",
            }

        # Sync to Google Calendar
        cal_service = CalendarService(organization_id=org_id)
        gcal_result = await cal_service.create_google_event(
            title=appointment.title,
            start_time=start_time,
            end_time=end_time,
            customer_email=email,
        )

        await appt_service.update_google_event_id(
            appointment.id,
            event_id=gcal_result["event_id"],
            meet_url=gcal_result["meet_url"],
        )

        # Send confirmation email + SMS
        if email:
            try:
                notif_svc = NotificationService(db)
                await notif_svc.send_appointment_confirmation(
                    organization_id=org_id,
                    customer_email=email,
                    customer_phone=args.get("phone") or session_data.get("collected_lead_data", {}).get("phone"),
                    customer_name=name,
                    appointment_date=date_str,
                    appointment_time=time_str,
                    service_type=service_type,
                    meet_url=gcal_result.get("meet_url"),
                    appointment_id=appointment.id,
                    customer_id=customer.id,
                )
            except Exception as e:
                logger.error("appointment_confirmation_email_failed", error=str(e))

        # Keep lead data in session for post-call lead creation
        lead_data_dict = session_data.setdefault("collected_lead_data", {})
        lead_data_dict.update({
            "full_name": name,
            "email": email,
            "phone": args.get("phone") or lead_data_dict.get("phone"),
            "service_needed": service_type,
            "preferred_date": date_str,
            "preferred_time": time_str,
        })

        session_data["appointment_booked"] = True
        session_data["appointment_id"] = str(appointment.id)

        formatted_start = start_time.strftime("%A, %B %d, %Y at %I:%M %p")
        return {
            "booked": True,
            "appointment_id": str(appointment.id),
            "meet_url": gcal_result.get("meet_url"),
            "scheduled_for": formatted_start,
            "message": f"Appointment successfully booked for {name} on {formatted_start}.",
        }

    # ---------------------------------------------------------------
    # transfer_to_human
    # ---------------------------------------------------------------
    elif tool_name == "transfer_to_human":
        reason = args.get("reason", "Customer requested human assistance")
        session_data["transfer_requested"] = True
        session_data["transfer_reason"] = reason

        return {
            "transfer_initiated": True,
            "reason": reason,
            "message": "This conversation has been flagged for human follow-up. A team member will reach out shortly.",
        }

    else:
        logger.warning("unknown_tool_call", tool_name=tool_name)
        return {"error": f"Unknown tool: {tool_name}"}


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@router.post("/start", response_model=StartSessionResponse)
async def start_chat_session(req: StartSessionRequest):
    """Start a new voice assistant conversation session."""
    session_id = str(uuid.uuid4())

    # Customize system prompt with business info and current date
    from app.integrations.gemini import SYSTEM_PROMPT
    current_date = datetime.datetime.now(datetime.timezone.utc).strftime("%A, %Y-%m-%d")
    
    custom_prompt = (
        f"You are Nova, the AI voice assistant for {req.business_name}.\n"
        f"Business type: {req.business_type}.\n"
        f"Language preference: {req.language}.\n"
        f"CRITICAL CONTEXT: Today is {current_date}. If the user says 'next Monday', 'tomorrow', etc, YOU MUST figure out the exact date yourself based on today's date and pass the exact YYYY-MM-DD to your tools. DO NOT ask the user for the exact date.\n\n"
        + SYSTEM_PROMPT
    )

    engine = GeminiChatEngine(system_prompt=custom_prompt)

    greeting = f"Hello, welcome to {req.business_name}. I am {req.agent_name}, your virtual assistant. How can I help you today?"

    _active_sessions[session_id] = {
        "engine": engine,
        "started_at": datetime.datetime.now(datetime.timezone.utc),
        "business_name": req.business_name,
        "agent_name": req.agent_name,
        "collected_lead_data": {},
        "appointment_booked": False,
        "transfer_requested": False,
        "messages": [
            {"role": "agent", "message": greeting},
        ],
    }

    logger.info("chat_session_started", session_id=session_id, business=req.business_name)

    # Generate TTS for greeting
    audio_b64 = None
    try:
        from app.integrations.elevenlabs import ElevenLabsClient
        from app.config import settings
        import base64
        if settings.elevenlabs_api_key:
            el_client = ElevenLabsClient()
            audio_bytes = await el_client.generate_tts(greeting)
            if audio_bytes:
                audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        logger.warning("elevenlabs_tts_failed", error=str(e))

    return StartSessionResponse(
        session_id=session_id,
        greeting=greeting,
        agent_name=req.agent_name,
        audio_base64=audio_b64,
    )


@router.post("/message", response_model=ChatMessageResponse)
async def send_chat_message(
    req: ChatMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    """Send a message to the AI assistant and receive a response."""
    session = _active_sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found. Please start a new conversation.")

    engine: GeminiChatEngine = session["engine"]

    # Track user message
    session["messages"].append({"role": "customer", "message": req.message})

    # Create tool executor bound to this DB session
    async def tool_exec(name: str, args: dict) -> dict:
        return await _execute_tool(name, args, db, session)

    # Get Gemini response
    try:
        result = await engine.send_message(
            user_message=req.message,
            tool_executor=tool_exec,
        )
    except Exception as e:
        logger.exception("gemini_chat_error", session_id=req.session_id)
        raise HTTPException(status_code=500, detail=f"AI processing error: {str(e)}")

    ai_response = result["response"]
    tool_calls = result.get("tool_calls", [])

    # Track AI response
    session["messages"].append({"role": "agent", "message": ai_response})

    # Generate TTS using ElevenLabs if API key is present
    audio_b64 = None
    try:
        from app.integrations.elevenlabs import ElevenLabsClient
        from app.config import settings
        import base64
        if settings.elevenlabs_api_key:
            el_client = ElevenLabsClient()
            audio_bytes = await el_client.generate_tts(ai_response)
            if audio_bytes:
                audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        logger.warning("elevenlabs_tts_failed", error=str(e))

    return ChatMessageResponse(
        session_id=req.session_id,
        response=ai_response,
        audio_base64=audio_b64,
        tool_calls=[
            ToolCallResult(name=tc["name"], args=tc["args"], result=tc["result"])
            for tc in tool_calls
        ],
        is_transfer_requested=session.get("transfer_requested", False),
    )


@router.post("/end", response_model=EndSessionResponse)
async def end_chat_session(
    req: EndSessionRequest,
    db: AsyncSession = Depends(get_db),
):
    """End a conversation session and save transcript + call record to the database."""
    session = _active_sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    engine: GeminiChatEngine = session["engine"]
    org_id = _get_org_id()

    # Calculate duration
    started_at = session["started_at"]
    ended_at = datetime.datetime.now(datetime.timezone.utc)
    duration_seconds = int((ended_at - started_at).total_seconds())

    # Generate AI summary
    try:
        summary = await engine.generate_summary()
    except Exception:
        summary = "Chat session completed."

    # Get transcript
    transcript_data = engine.get_transcript()

    # Upsert customer if lead data was collected
    customer = None
    lead_data = session.get("collected_lead_data", {})
    if any(lead_data.values()):
        try:
            customer_service = CustomerService(db)
            customer = await customer_service.upsert_customer(
                organization_id=org_id,
                full_name=lead_data.get("full_name", "Web Chat Visitor"),
                phone=lead_data.get("phone"),
                email=lead_data.get("email"),
            )
        except Exception as e:
            logger.exception("end_session_customer_upsert_failed", error=str(e))

    # Save Call record
    call_id = None
    try:
        call_service = CallService(db)
        call = await call_service.complete_call(
            organization_id=org_id,
            agent_id=None,  # Web agent doesn't have a DB record yet
            customer_id=customer.id if customer else None,
            elevenlabs_conversation_id=f"web_chat_{req.session_id}",
            transcript_data=transcript_data,
            summary=summary,
            duration_seconds=duration_seconds,
            recording_url=None,
        )
        call_id = str(call.id)
    except Exception as e:
        logger.exception("end_session_call_save_failed", error=str(e))

    # Create Lead Profile if data was collected
    lead_created = False
    if customer and any(lead_data.values()) and call_id:
        try:
            lead_service = LeadService(db)
            lead = await lead_service.create_from_call(
                organization_id=org_id,
                customer_id=customer.id,
                call_id=uuid.UUID(call_id),
                data_collected=lead_data,
            )
            if lead:
                lead_created = True
                # Sync to CRM
                crm_service = CRMService(db)
                await crm_service.sync_lead_to_crm(lead)
        except Exception as e:
            logger.exception("end_session_lead_creation_failed", error=str(e))

    # Link appointment to this call if one was booked
    if session.get("appointment_booked") and session.get("appointment_id") and call_id:
        try:
            appt_id = uuid.UUID(session["appointment_id"])
            from app.models import Appointment
            appt = await db.get(Appointment, appt_id)
            if appt:
                appt.call_id = uuid.UUID(call_id)
                await db.commit()
        except Exception as e:
            logger.warning("end_session_appointment_link_failed", error=str(e))

    # Send summary email to business owner — use org settings (not hardcoded)
    if call_id:
        try:
            notif_svc = NotificationService(db)
            from app.models import Organization
            org_record = await db.get(Organization, org_id)
            notify_email = None
            if org_record:
                org_extra = org_record.settings or {}
                notify_email = org_extra.get("notify_email")
            if not notify_email:
                notify_email = "admin@localhost"
                logger.warning("end_session_no_notify_email_configured")

            await notif_svc.send_email(
                organization_id=org_id,
                to_email=notify_email,
                subject=f"Chat Summary: {lead_data.get('full_name', 'Web Visitor')}",
                body=f"Duration: {duration_seconds}s\nSummary:\n{summary}",
                call_id=uuid.UUID(call_id),
                customer_id=customer.id if customer else None,
            )
        except Exception as e:
            logger.exception("end_session_notification_failed", error=str(e))

    # Clean up session
    _active_sessions.pop(req.session_id, None)

    logger.info(
        "chat_session_ended",
        session_id=req.session_id,
        duration=duration_seconds,
        lead_created=lead_created,
        appointment_booked=session.get("appointment_booked", False),
    )

    return EndSessionResponse(
        session_id=req.session_id,
        call_id=call_id,
        summary=summary,
        duration_seconds=duration_seconds,
        lead_created=lead_created,
        appointment_booked=session.get("appointment_booked", False),
    )


@router.get("/sessions")
async def list_active_sessions():
    """List currently active chat sessions (admin/debug endpoint)."""
    sessions = []
    for sid, data in _active_sessions.items():
        sessions.append({
            "session_id": sid,
            "agent_name": data.get("agent_name", "Nova"),
            "business_name": data.get("business_name", "Unknown"),
            "started_at": data["started_at"].isoformat(),
            "message_count": len(data.get("messages", [])),
        })
    return {"active_sessions": sessions, "count": len(sessions)}
