"""
Inbound Voice Agent — Database Models
AUTOMATE · QUALIFY · BOOK · GROW

All SQLAlchemy ORM models for the full workflow:
  Incoming Call → AI Voice Agent → Qualify Lead → Take Action → Follow Up
"""
import enum
import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Boolean, Integer, Float, Text,
    DateTime, ForeignKey, Enum as SAEnum, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

Base = declarative_base()


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class BusinessType(str, enum.Enum):
    real_estate   = "real_estate"
    home_services = "home_services"
    healthcare    = "healthcare"
    medspa        = "medspa"
    agency        = "agency"
    general       = "general"


class CallStatus(str, enum.Enum):
    ongoing      = "ongoing"
    completed    = "completed"
    failed       = "failed"
    transferred  = "transferred"
    missed       = "missed"


class CallDirection(str, enum.Enum):
    inbound  = "inbound"
    outbound = "outbound"


class LeadStatus(str, enum.Enum):
    new          = "new"
    qualified    = "qualified"
    unqualified  = "unqualified"
    booked       = "booked"
    followed_up  = "followed_up"
    converted    = "converted"
    lost         = "lost"


class AppointmentStatus(str, enum.Enum):
    scheduled  = "scheduled"
    confirmed  = "confirmed"
    cancelled  = "cancelled"
    completed  = "completed"
    no_show    = "no_show"
    rescheduled = "rescheduled"


class AgentStatus(str, enum.Enum):
    active   = "active"
    inactive = "inactive"
    draft    = "draft"


class UserRole(str, enum.Enum):
    admin   = "admin"
    manager = "manager"
    viewer  = "viewer"


class SentimentType(str, enum.Enum):
    positive = "positive"
    neutral  = "neutral"
    negative = "negative"


class NotificationStatus(str, enum.Enum):
    pending = "pending"
    sent    = "sent"
    failed  = "failed"


# ---------------------------------------------------------------------------
# Base mixin: every table has a tenant (organization_id)
# ---------------------------------------------------------------------------

class TenantMixin:
    """Adds multi-tenant isolation column to every table."""
    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


# ---------------------------------------------------------------------------
# 1. Organization  (SaaS Tenant)
# ---------------------------------------------------------------------------

class Organization(Base):
    """
    One organization = one business (e.g. 'Downtown Dental Clinic').
    Each org has its own agents, customers, leads, appointments.
    """
    __tablename__ = "organizations"

    id   = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=True)  # e.g. "downtown-dental"

    # Business configuration
    business_type = Column(SAEnum(BusinessType), default=BusinessType.general, nullable=False)
    timezone      = Column(String(50), default="UTC", nullable=False)
    working_hours = Column(JSONB, nullable=True)  # {"mon":{"start":"09:00","end":"17:00"}, ...}
    website_url   = Column(String(500), nullable=True)
    logo_url      = Column(String(500), nullable=True)

    # Phone & Transfer
    twilio_phone_number   = Column(String(20), nullable=True)
    transfer_phone_number = Column(String(20), nullable=True)  # human agent number

    # Integration tokens (encrypted at application layer)
    google_calendar_credentials = Column(JSONB, nullable=True)   # encrypted OAuth tokens
    airtable_api_key            = Column(String(500), nullable=True)  # encrypted
    airtable_base_id            = Column(String(100), nullable=True)
    resend_api_key              = Column(String(500), nullable=True)  # encrypted

    # Settings
    settings = Column(JSONB, nullable=True)  # misc config per org

    # SaaS plan
    plan = Column(String(20), default="starter", nullable=False)  # starter / pro / enterprise

    is_active  = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    users        = relationship("User",        back_populates="organization", lazy="select")
    agents       = relationship("Agent",       back_populates="organization", lazy="select")
    customers    = relationship("Customer",    back_populates="organization", lazy="select")
    calls        = relationship("Call",        back_populates="organization", lazy="select")
    appointments = relationship("Appointment", back_populates="organization", lazy="select")


# ---------------------------------------------------------------------------
# 2. User  (Auth)
# ---------------------------------------------------------------------------

class User(TenantMixin, Base):
    """Business owner or staff member who logs into the dashboard."""
    __tablename__ = "users"

    id              = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email           = Column(String(255), nullable=False, unique=True)
    hashed_password = Column(String(255), nullable=False)
    full_name       = Column(String(255), nullable=False)
    role            = Column(SAEnum(UserRole), default=UserRole.admin, nullable=False)
    is_active       = Column(Boolean, default=True, nullable=False)
    last_login_at   = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    organization   = relationship("Organization", back_populates="users")
    refresh_tokens = relationship("RefreshToken", back_populates="user", lazy="select")

    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_org", "organization_id"),
    )


class RefreshToken(Base):
    """Stored refresh tokens for JWT rotation."""
    __tablename__ = "refresh_tokens"

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash = Column(String(255), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked    = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="refresh_tokens")


# ---------------------------------------------------------------------------
# 3. Agent  (ElevenLabs Voice Agent config)
# ---------------------------------------------------------------------------

class Agent(TenantMixin, Base):
    """
    AI Voice Agent — configured in ElevenLabs, referenced here.
    Each org can have multiple agents (one per business type / use-case).
    """
    __tablename__ = "agents"

    id                  = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name                = Column(String(255), nullable=False)
    elevenlabs_agent_id = Column(String(255), nullable=False, unique=True)

    # Prompt configuration
    system_prompt  = Column(Text, nullable=True)
    first_message  = Column(Text, nullable=True)
    business_type  = Column(SAEnum(BusinessType), default=BusinessType.general)

    # Voice & LLM
    voice_id  = Column(String(255), nullable=True)
    language  = Column(String(10), default="en", nullable=False)
    llm_model = Column(String(100), nullable=True)  # e.g. "gpt-4o", "claude-3-5-sonnet"

    # Tools that this agent can call (ElevenLabs tool names)
    tools_config = Column(JSONB, nullable=True)

    status = Column(SAEnum(AgentStatus), default=AgentStatus.active, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    organization = relationship("Organization", back_populates="agents")
    calls        = relationship("Call", back_populates="agent", lazy="select")


# ---------------------------------------------------------------------------
# 4. Customer  (Lead / Caller)
# ---------------------------------------------------------------------------

class Customer(TenantMixin, Base):
    """
    Person who calls in.
    Created/updated during the call when agent collects info.
    """
    __tablename__ = "customers"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    full_name   = Column(String(255), nullable=False)
    phone       = Column(String(50),  nullable=True)
    email       = Column(String(255), nullable=True)
    external_id = Column(String(255), nullable=True)  # Airtable record ID, etc.

    # CRM sync
    airtable_contact_id = Column(String(100), nullable=True)
    crm_synced_at       = Column(DateTime(timezone=True), nullable=True)

    metadata_json = Column(JSONB, nullable=True)  # extra data per business type

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    organization = relationship("Organization", back_populates="customers")
    calls        = relationship("Call",        back_populates="customer", lazy="select")
    leads        = relationship("LeadProfile", back_populates="customer", lazy="select")
    appointments = relationship("Appointment", back_populates="customer", lazy="select")

    __table_args__ = (
        Index("ix_customers_phone_org", "phone", "organization_id"),
        Index("ix_customers_email_org", "email", "organization_id"),
    )


# ---------------------------------------------------------------------------
# 5. Call  (Every inbound call session)
# ---------------------------------------------------------------------------

class Call(TenantMixin, Base):
    """
    One Call = one ElevenLabs conversation session.
    Step 1 → 2 in the workflow: Incoming Call + AI Voice Agent.
    """
    __tablename__ = "calls"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id    = Column(UUID(as_uuid=True), ForeignKey("agents.id"),    nullable=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=True)

    # External IDs
    elevenlabs_conversation_id = Column(String(255), unique=True, nullable=True)
    twilio_call_sid            = Column(String(100), nullable=True)

    # Call metadata
    status    = Column(SAEnum(CallStatus),    default=CallStatus.ongoing,  nullable=False)
    direction = Column(SAEnum(CallDirection), default=CallDirection.inbound, nullable=False)

    caller_phone = Column(String(50), nullable=True)  # from Twilio
    duration_seconds = Column(Integer, default=0, nullable=False)

    # Recording
    recording_url = Column(String(1000), nullable=True)

    # Transfer info (if call was transferred to human)
    transferred_to_phone = Column(String(50), nullable=True)
    transfer_reason      = Column(Text, nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    ended_at   = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    organization  = relationship("Organization", back_populates="calls")
    agent         = relationship("Agent",        back_populates="calls")
    customer      = relationship("Customer",     back_populates="calls")
    transcript    = relationship("Transcript",   back_populates="call", uselist=False, lazy="select")
    lead_profile  = relationship("LeadProfile",  back_populates="call", uselist=False, lazy="select")
    appointment   = relationship("Appointment",  back_populates="call", uselist=False, lazy="select")
    notifications = relationship("Notification", back_populates="call", lazy="select")

    __table_args__ = (
        Index("ix_calls_org_created", "organization_id", "created_at"),
        Index("ix_calls_elevenlabs_id", "elevenlabs_conversation_id"),
    )


# ---------------------------------------------------------------------------
# 6. Transcript  (Post-call data from ElevenLabs)
# ---------------------------------------------------------------------------

class Transcript(TenantMixin, Base):
    """
    Full conversation transcript + AI summary.
    Saved after call ends via ElevenLabs post-call webhook.
    Step 5 → Follow Up: log call recording and transcript.
    """
    __tablename__ = "transcripts"

    id      = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id = Column(UUID(as_uuid=True), ForeignKey("calls.id", ondelete="CASCADE"),
                     nullable=False, unique=True)

    # Raw transcript from ElevenLabs
    full_transcript = Column(JSONB, nullable=True)  # list of {role, message, time_in_call_secs}

    # AI-generated summary
    summary   = Column(Text, nullable=True)
    sentiment = Column(SAEnum(SentimentType), default=SentimentType.neutral, nullable=True)

    # Extracted data points (from ElevenLabs analysis or our own extraction)
    data_collection_results = Column(JSONB, nullable=True)  # ElevenLabs collected variables

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    call = relationship("Call", back_populates="transcript")


# ---------------------------------------------------------------------------
# 7. LeadProfile  (Qualified lead data — Step 3: Qualify Lead)
# ---------------------------------------------------------------------------

class LeadProfile(TenantMixin, Base):
    """
    Structured lead data collected by the agent during the call.
    Step 3: Collect name, email, phone, service needed, preferred date/time.
    Step 4: Take Action — qualify, score, book.
    """
    __tablename__ = "lead_profiles"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id     = Column(UUID(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)

    # 5 key info fields (from image: Qualify Lead section)
    full_name      = Column(String(255), nullable=True)
    email          = Column(String(255), nullable=True)
    phone          = Column(String(50),  nullable=True)
    service_needed = Column(String(500), nullable=True)
    preferred_date = Column(String(100), nullable=True)  # "2024-01-15" or "next Monday"
    preferred_time = Column(String(100), nullable=True)  # "10:00 AM" or "morning"

    # Business-type specific extra fields
    budget_range  = Column(String(100), nullable=True)  # real estate
    location      = Column(String(500), nullable=True)  # real estate / home services
    insurance_info = Column(String(255), nullable=True) # healthcare
    num_people    = Column(Integer, nullable=True)       # home services / events

    # Qualification
    status               = Column(SAEnum(LeadStatus), default=LeadStatus.new, nullable=False)
    qualification_score  = Column(Integer, default=0, nullable=False)  # 0-100
    is_qualified         = Column(Boolean, default=False, nullable=False)
    disqualification_reason = Column(Text, nullable=True)
    business_type        = Column(SAEnum(BusinessType), nullable=True)

    # CRM sync
    airtable_lead_id  = Column(String(100), nullable=True)
    crm_synced_at     = Column(DateTime(timezone=True), nullable=True)

    # Extra data collected by agent
    raw_collected_data = Column(JSONB, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    call     = relationship("Call",     back_populates="lead_profile")
    customer = relationship("Customer", back_populates="leads")

    __table_args__ = (
        Index("ix_leads_org_status", "organization_id", "status"),
        Index("ix_leads_org_created", "organization_id", "created_at"),
    )


# ---------------------------------------------------------------------------
# 8. Appointment  (Booked slot — Step 4: Take Action → Book in calendar)
# ---------------------------------------------------------------------------

class Appointment(TenantMixin, Base):
    """
    Appointment booked by the agent during the call.
    Synced to Google Calendar. Confirmation sent via email/SMS.
    """
    __tablename__ = "appointments"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id     = Column(UUID(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)

    # Google Calendar
    google_event_id = Column(String(255), unique=True, nullable=True)
    google_meet_url = Column(String(500), nullable=True)

    # Appointment details
    title        = Column(String(500), nullable=False)
    service_type = Column(String(255), nullable=True)
    notes        = Column(Text, nullable=True)

    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time   = Column(DateTime(timezone=True), nullable=False)

    status = Column(SAEnum(AppointmentStatus), default=AppointmentStatus.scheduled, nullable=False)

    # Notification tracking
    confirmation_sent    = Column(Boolean, default=False, nullable=False)
    reminder_sent        = Column(Boolean, default=False, nullable=False)
    confirmation_sent_at = Column(DateTime(timezone=True), nullable=True)

    # CRM sync
    airtable_appointment_id = Column(String(100), nullable=True)
    crm_synced_at           = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    organization = relationship("Organization", back_populates="appointments")
    call         = relationship("Call",     back_populates="appointment")
    customer     = relationship("Customer", back_populates="appointments")
    notifications = relationship("Notification", back_populates="appointment", lazy="select")

    __table_args__ = (
        Index("ix_appointments_org_start", "organization_id", "start_time"),
        Index("ix_appointments_status", "organization_id", "status"),
    )


# ---------------------------------------------------------------------------
# 9. Notification  (Step 5: Follow Up — email/SMS tracking)
# ---------------------------------------------------------------------------

class Notification(TenantMixin, Base):
    """
    Every email or SMS sent after a call/appointment.
    Tracks: send summary, log recording, trigger follow-up, track results.
    """
    __tablename__ = "notifications"

    id             = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id        = Column(UUID(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True)
    appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    customer_id    = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)

    # Type: "call_summary_email", "appointment_confirmation_email",
    #       "appointment_confirmation_sms", "reminder_sms", "follow_up_email"
    notification_type = Column(String(100), nullable=False)
    channel           = Column(String(20),  nullable=False)   # "email" | "sms"

    recipient_email = Column(String(255), nullable=True)
    recipient_phone = Column(String(50),  nullable=True)

    subject     = Column(String(500), nullable=True)
    body_text   = Column(Text, nullable=True)
    template_id = Column(String(100), nullable=True)

    status     = Column(SAEnum(NotificationStatus), default=NotificationStatus.pending, nullable=False)
    sent_at    = Column(DateTime(timezone=True), nullable=True)
    error_msg  = Column(Text, nullable=True)

    # Provider message ID (Resend ID or Twilio SID)
    provider_message_id = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    call        = relationship("Call",        back_populates="notifications")
    appointment = relationship("Appointment", back_populates="notifications")


# ---------------------------------------------------------------------------
# 10. BusinessAction  (Tool calls made by agent — audit log)
# ---------------------------------------------------------------------------

class BusinessAction(TenantMixin, Base):
    """
    Audit log of every tool the AI agent invoked during a call.
    e.g. collect_lead_info, check_availability, book_appointment, transfer_to_human
    """
    __tablename__ = "business_actions"

    id      = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id = Column(UUID(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True)

    action_type = Column(String(100), nullable=False)   # e.g. "book_appointment"
    parameters  = Column(JSONB, nullable=True)          # input to the tool
    result      = Column(JSONB, nullable=True)          # output returned to agent
    status      = Column(String(20), default="executed", nullable=False)
    error_msg   = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_business_actions_call", "call_id"),
    )


# ---------------------------------------------------------------------------
# 11. AuditLog  (System audit trail)
# ---------------------------------------------------------------------------

class AuditLog(TenantMixin, Base):
    """System-level audit log for compliance and debugging."""
    __tablename__ = "audit_logs"

    id            = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id       = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action        = Column(String(100), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id   = Column(UUID(as_uuid=True), nullable=True)
    details       = Column(JSONB, nullable=True)
    ip_address    = Column(String(45), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
