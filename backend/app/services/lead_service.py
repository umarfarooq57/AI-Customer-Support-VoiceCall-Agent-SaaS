import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import LeadProfile, LeadStatus

logger = structlog.get_logger()

class LeadService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_from_call(
        self,
        organization_id: UUID,
        customer_id: UUID,
        call_id: UUID,
        data_collected: dict
    ) -> LeadProfile | None:
        """
        Extracts lead information from the AI's data collection and creates a LeadProfile.
        Also runs a basic qualification scoring algorithm.
        """
        # If no data was collected, we don't create a lead profile (it's just a general call)
        if not data_collected or not isinstance(data_collected, dict):
            logger.info("no_lead_data_collected", call_id=str(call_id))
            return None

        # 1. Extract standard fields
        full_name = data_collected.get("full_name") or data_collected.get("name")
        email = data_collected.get("email")
        phone = data_collected.get("phone")
        service_needed = data_collected.get("service_needed") or data_collected.get("service")
        preferred_date = data_collected.get("preferred_date") or data_collected.get("date")
        preferred_time = data_collected.get("preferred_time") or data_collected.get("time")

        # If we didn't get at least a service requirement or contact info, ignore
        if not any([email, phone, service_needed]):
            logger.info("insufficient_lead_data", call_id=str(call_id))
            return None

        # 2. Basic Qualification Scoring Engine (0-100)
        score = 0
        if full_name: score += 10
        if phone: score += 30
        if email: score += 20
        if service_needed: score += 30
        if preferred_date or preferred_time: score += 10

        is_qualified = score >= 50
        status = LeadStatus.qualified if is_qualified else LeadStatus.unqualified

        # 3. Create the Lead Profile
        lead = LeadProfile(
            organization_id=organization_id,
            customer_id=customer_id,
            call_id=call_id,
            full_name=full_name,
            email=email,
            phone=phone,
            service_needed=service_needed,
            preferred_date=preferred_date,
            preferred_time=preferred_time,
            status=status,
            qualification_score=score,
            is_qualified=is_qualified,
            raw_collected_data=data_collected
        )
        self.session.add(lead)
        await self.session.commit()
        await self.session.refresh(lead)

        logger.info(
            "lead_profile_created",
            lead_id=str(lead.id),
            score=score,
            is_qualified=is_qualified
        )
        return lead
