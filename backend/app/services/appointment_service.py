"""
Inbound Voice Agent — Appointment Service
AUTOMATE · QUALIFY · BOOK · GROW

Handles appointment booking with:
  - Conflict detection (no double-bookings)
  - Working hours enforcement
  - Timezone-aware scheduling
  - Proper date/time parsing
"""
import structlog
import datetime
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.models import Appointment, AppointmentStatus, Organization

logger = structlog.get_logger()


class AppointmentConflictError(Exception):
    """Raised when a booking conflicts with an existing appointment."""
    pass


class OutsideWorkingHoursError(Exception):
    """Raised when a booking is outside business working hours."""
    pass


class AppointmentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _check_conflict(
        self,
        organization_id: UUID,
        start_time: datetime.datetime,
        end_time: datetime.datetime,
        exclude_id: UUID | None = None,
    ) -> bool:
        """
        Check if a proposed appointment slot conflicts with any existing
        non-cancelled appointments for this organization.

        Returns True if there IS a conflict.
        """
        conditions = [
            Appointment.organization_id == organization_id,
            Appointment.status.in_([
                AppointmentStatus.scheduled,
                AppointmentStatus.confirmed,
                AppointmentStatus.rescheduled,
            ]),
            # Overlap logic: existing.start < new.end AND existing.end > new.start
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        ]

        if exclude_id:
            conditions.append(Appointment.id != exclude_id)

        stmt = select(Appointment.id).where(and_(*conditions)).limit(1)
        result = await self.session.execute(stmt)
        conflict = result.scalar_one_or_none()

        if conflict:
            logger.warning(
                "appointment_conflict_detected",
                org_id=str(organization_id),
                proposed_start=start_time.isoformat(),
                proposed_end=end_time.isoformat(),
                conflicting_id=str(conflict),
            )

        return conflict is not None

    async def _check_working_hours(
        self,
        organization_id: UUID,
        start_time: datetime.datetime,
    ) -> bool:
        """
        Check if the proposed time falls within organization's working hours.
        Returns True if within working hours (or if no hours are configured).
        """
        org = await self.session.get(Organization, organization_id)
        if not org or not org.working_hours:
            return True  # No working hours = always open

        from app.utils.datetime_utils import is_within_working_hours
        return is_within_working_hours(
            dt=start_time,
            working_hours=org.working_hours,
            timezone=org.timezone or "UTC",
        )

    async def book_appointment(
        self,
        organization_id: UUID,
        customer_id: UUID,
        call_id: UUID | None,
        title: str,
        service_type: str,
        start_time: datetime.datetime,
        end_time: datetime.datetime,
        notes: str = "",
        enforce_conflicts: bool = True,
        enforce_working_hours: bool = True,
    ) -> Appointment:
        """
        Creates an appointment in the database with conflict detection
        and working hours enforcement.

        Raises:
          AppointmentConflictError: If slot is already booked
          OutsideWorkingHoursError: If time is outside business hours
        """
        # 1. Check working hours
        if enforce_working_hours:
            within_hours = await self._check_working_hours(organization_id, start_time)
            if not within_hours:
                org = await self.session.get(Organization, organization_id)
                tz_name = org.timezone if org else "UTC"
                raise OutsideWorkingHoursError(
                    f"The requested time is outside business working hours. "
                    f"Please choose a time during regular business hours (timezone: {tz_name})."
                )

        # 2. Check for conflicts
        if enforce_conflicts:
            has_conflict = await self._check_conflict(organization_id, start_time, end_time)
            if has_conflict:
                raise AppointmentConflictError(
                    f"This time slot is already booked. "
                    f"Please choose a different time."
                )

        # 3. Create the appointment
        appointment = Appointment(
            organization_id=organization_id,
            customer_id=customer_id,
            call_id=call_id,
            title=title,
            service_type=service_type,
            start_time=start_time,
            end_time=end_time,
            notes=notes,
            status=AppointmentStatus.scheduled,
        )
        self.session.add(appointment)
        await self.session.commit()
        await self.session.refresh(appointment)

        logger.info(
            "appointment_created",
            appointment_id=str(appointment.id),
            start=start_time.isoformat(),
            end=end_time.isoformat(),
            service=service_type,
        )
        return appointment

    async def update_google_event_id(
        self,
        appointment_id: UUID,
        event_id: str,
        meet_url: str | None = None,
    ) -> None:
        """Updates the appointment with the synced Google Calendar Event ID."""
        appointment = await self.session.get(Appointment, appointment_id)
        if appointment:
            appointment.google_event_id = event_id
            appointment.google_meet_url = meet_url
            await self.session.commit()

    async def cancel_appointment(
        self,
        appointment_id: UUID,
        organization_id: UUID,
    ) -> Appointment | None:
        """Cancel an appointment and update its status."""
        stmt = select(Appointment).where(
            and_(
                Appointment.id == appointment_id,
                Appointment.organization_id == organization_id,
            )
        )
        result = await self.session.execute(stmt)
        appointment = result.scalar_one_or_none()

        if not appointment:
            return None

        appointment.status = AppointmentStatus.cancelled
        await self.session.commit()
        await self.session.refresh(appointment)

        logger.info("appointment_cancelled", appointment_id=str(appointment_id))
        return appointment

    async def reschedule_appointment(
        self,
        appointment_id: UUID,
        organization_id: UUID,
        new_start_time: datetime.datetime,
        new_end_time: datetime.datetime,
    ) -> Appointment | None:
        """Reschedule an existing appointment to a new time."""
        stmt = select(Appointment).where(
            and_(
                Appointment.id == appointment_id,
                Appointment.organization_id == organization_id,
            )
        )
        result = await self.session.execute(stmt)
        appointment = result.scalar_one_or_none()

        if not appointment:
            return None

        # Check for conflicts at the new time (excluding this appointment)
        has_conflict = await self._check_conflict(
            organization_id, new_start_time, new_end_time, exclude_id=appointment_id
        )
        if has_conflict:
            raise AppointmentConflictError("The new time slot is already booked.")

        appointment.start_time = new_start_time
        appointment.end_time = new_end_time
        appointment.status = AppointmentStatus.rescheduled
        await self.session.commit()
        await self.session.refresh(appointment)

        logger.info(
            "appointment_rescheduled",
            appointment_id=str(appointment_id),
            new_start=new_start_time.isoformat(),
        )
        return appointment

    async def get_upcoming_appointments(
        self,
        organization_id: UUID,
        limit: int = 10,
    ) -> list[Appointment]:
        """Fetch upcoming scheduled appointments."""
        stmt = (
            select(Appointment)
            .where(
                and_(
                    Appointment.organization_id == organization_id,
                    Appointment.status.in_([
                        AppointmentStatus.scheduled,
                        AppointmentStatus.confirmed,
                        AppointmentStatus.rescheduled,
                    ]),
                    Appointment.start_time >= datetime.datetime.now(datetime.timezone.utc),
                )
            )
            .order_by(Appointment.start_time.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
