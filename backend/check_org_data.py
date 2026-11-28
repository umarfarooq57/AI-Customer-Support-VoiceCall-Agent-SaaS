import asyncio
from app.database import AsyncSessionLocal
from app.models import Organization, Call, LeadProfile, Appointment
from sqlalchemy import select

async def main():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Organization))
        orgs = result.scalars().all()
        print(f"Total organizations: {len(orgs)}")
        for org in orgs:
            c_res = await session.execute(select(Call).where(Call.organization_id == org.id))
            calls = c_res.scalars().all()
            l_res = await session.execute(select(LeadProfile).where(LeadProfile.organization_id == org.id))
            leads = l_res.scalars().all()
            a_res = await session.execute(select(Appointment).where(Appointment.organization_id == org.id))
            appts = a_res.scalars().all()
            print(f"- Org '{org.name}' ({org.id}): {len(calls)} calls, {len(leads)} leads, {len(appts)} appointments")
            for c in calls[:3]:
                print(f"    Call: {c.status} | Duration: {c.duration_seconds}s | Created: {c.created_at}")
            for a in appts[:3]:
                print(f"    Appt: {a.title} | Start: {a.start_time}")

if __name__ == "__main__":
    asyncio.run(main())
