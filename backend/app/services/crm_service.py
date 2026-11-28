"""
Inbound Voice Agent — CRM Sync Service
AUTOMATE · QUALIFY · BOOK · GROW

Handles syncing LeadProfiles to external CRMs.
Currently supports Airtable. Architecture ready for HubSpot/Salesforce.

PRODUCTION-READY: Uses real Airtable API with proper fallback
to mock mode when API keys are not configured.
"""
import datetime
import structlog
import httpx
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import LeadProfile, Organization

logger = structlog.get_logger()


class CRMService:
    """
    Handles syncing LeadProfiles to external CRMs like Airtable, HubSpot, or Salesforce.
    """
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _get_airtable_config(self, organization_id: UUID) -> dict:
        """Retrieve Airtable config from Organization or global settings."""
        org = await self.session.get(Organization, organization_id)

        api_key = None
        base_id = None

        # Try org-level keys first
        if org:
            api_key = org.airtable_api_key
            base_id = org.airtable_base_id

        # Fall back to global settings
        if not api_key or not base_id:
            from app.config import settings
            api_key = api_key or settings.airtable_api_key
            base_id = base_id or settings.airtable_base_id

        return {
            "api_key": api_key,
            "base_id": base_id,
        }

    async def sync_lead_to_crm(self, lead: LeadProfile) -> None:
        """
        Pushes a new or updated LeadProfile to the external CRM.
        Currently supports Airtable. Falls back to mock mode if not configured.
        """
        logger.info("syncing_lead_to_crm", lead_id=str(lead.id))

        config = await self._get_airtable_config(lead.organization_id)
        api_key = config.get("api_key")
        base_id = config.get("base_id")

        if not api_key or not base_id:
            logger.warning(
                "crm_sync_skipped_no_credentials",
                lead_id=str(lead.id),
                has_api_key=bool(api_key),
                has_base_id=bool(base_id),
            )
            # Mark as "synced" with a note that it was skipped
            lead.airtable_lead_id = "not_configured"
            lead.crm_synced_at = datetime.datetime.now(datetime.timezone.utc)
            self.session.add(lead)
            await self.session.commit()
            return

        # Build Airtable record
        table_name = "Leads"  # Default table name, can be made configurable
        url = f"https://api.airtable.com/v0/{base_id}/{table_name}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        fields = {
            "Name": lead.full_name or "Unknown",
            "Phone": lead.phone or "",
            "Email": lead.email or "",
            "Service Needed": lead.service_needed or "",
            "Preferred Date": lead.preferred_date or "",
            "Preferred Time": lead.preferred_time or "",
            "Status": lead.status.value if lead.status else "new",
            "Qualification Score": lead.qualification_score or 0,
            "Is Qualified": lead.is_qualified or False,
        }

        # Add business-type specific fields if present
        if lead.budget_range:
            fields["Budget Range"] = lead.budget_range
        if lead.location:
            fields["Location"] = lead.location

        payload = {"fields": fields}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if lead.airtable_lead_id and lead.airtable_lead_id != "not_configured":
                    # UPDATE existing record
                    update_url = f"{url}/{lead.airtable_lead_id}"
                    response = await client.patch(update_url, json=payload, headers=headers)
                else:
                    # CREATE new record
                    response = await client.post(url, json=payload, headers=headers)

                if response.status_code in (200, 201):
                    data = response.json()
                    record_id = data.get("id")

                    lead.airtable_lead_id = record_id
                    lead.crm_synced_at = datetime.datetime.now(datetime.timezone.utc)
                    self.session.add(lead)
                    await self.session.commit()

                    logger.info(
                        "lead_synced_to_airtable",
                        lead_id=str(lead.id),
                        airtable_id=record_id,
                    )
                else:
                    logger.error(
                        "airtable_sync_failed",
                        lead_id=str(lead.id),
                        status=response.status_code,
                        error=response.text[:500],
                    )
        except httpx.TimeoutException:
            logger.error("airtable_sync_timeout", lead_id=str(lead.id))
        except Exception as e:
            logger.exception("airtable_sync_error", lead_id=str(lead.id), error=str(e))

    async def sync_appointment_to_crm(
        self,
        organization_id: UUID,
        customer_name: str,
        service_type: str,
        appointment_date: str,
        appointment_time: str,
        status: str = "scheduled",
    ) -> str | None:
        """
        Sync an appointment record to CRM.
        Returns the CRM record ID or None.
        """
        config = await self._get_airtable_config(organization_id)
        api_key = config.get("api_key")
        base_id = config.get("base_id")

        if not api_key or not base_id:
            return None

        table_name = "Appointments"
        url = f"https://api.airtable.com/v0/{base_id}/{table_name}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "fields": {
                "Customer Name": customer_name,
                "Service": service_type,
                "Date": appointment_date,
                "Time": appointment_time,
                "Status": status,
            }
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code in (200, 201):
                    data = response.json()
                    return data.get("id")
                else:
                    logger.error("airtable_appointment_sync_failed", status=response.status_code)
        except Exception as e:
            logger.exception("airtable_appointment_sync_error", error=str(e))

        return None
