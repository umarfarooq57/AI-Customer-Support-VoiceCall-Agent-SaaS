from datetime import datetime, timezone, timedelta
from typing import List, Any, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from sqlalchemy.orm import joinedload

from app.database import get_db
from app.models import Call, LeadProfile, Customer, Transcript, Appointment
from app.api.deps import get_current_org_id

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/calls")
async def get_recent_calls(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    org_id: UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    """Fetch recent calls for the dashboard."""
    stmt = (
        select(Call)
        .options(
            joinedload(Call.customer),
            joinedload(Call.transcript),
            joinedload(Call.lead_profile)
        )
        .where(Call.organization_id == org_id)
        .order_by(desc(Call.created_at))
        .limit(limit)
        .offset(offset)
    )
    
    result = await db.execute(stmt)
    calls = result.unique().scalars().all()
    
    # Count total
    count_stmt = select(func.count(Call.id)).where(Call.organization_id == org_id)
    total = await db.scalar(count_stmt) or 0
    
    return {
        "items": [
            {
                "id": str(c.id),
                "status": c.status.value,
                "direction": c.direction.value,
                "duration_seconds": c.duration_seconds,
                "started_at": c.started_at,
                "created_at": c.created_at,
                "summary": c.transcript.summary if c.transcript else None,
                "recording_url": c.recording_url,
                "customer": {
                    "id": str(c.customer.id),
                    "name": c.customer.full_name,
                    "phone": c.customer.phone
                } if c.customer else None,
                "has_lead": c.lead_profile is not None
            }
            for c in calls
        ],
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.get("/leads")
async def get_recent_leads(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    org_id: UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    """Fetch recent qualified/unqualified leads for the dashboard."""
    stmt = (
        select(LeadProfile)
        .options(joinedload(LeadProfile.customer))
        .where(LeadProfile.organization_id == org_id)
        .order_by(desc(LeadProfile.created_at))
        .limit(limit)
        .offset(offset)
    )
    
    result = await db.execute(stmt)
    leads = result.scalars().all()
    
    count_stmt = select(func.count(LeadProfile.id)).where(LeadProfile.organization_id == org_id)
    total = await db.scalar(count_stmt) or 0
    
    return {
        "items": [
            {
                "id": str(l.id),
                "call_id": str(l.call_id) if l.call_id else None,
                "status": l.status.value,
                "qualification_score": l.qualification_score,
                "is_qualified": l.is_qualified,
                "full_name": l.full_name,
                "phone": l.phone,
                "email": l.email,
                "service_needed": l.service_needed,
                "preferred_date": l.preferred_date,
                "preferred_time": l.preferred_time,
                "created_at": l.created_at,
            }
            for l in leads
        ],
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.get("/appointments")
async def get_recent_appointments(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    org_id: UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    """Fetch booked appointments for the dashboard."""
    stmt = (
        select(Appointment)
        .options(joinedload(Appointment.customer))
        .where(Appointment.organization_id == org_id)
        .order_by(desc(Appointment.start_time))
        .limit(limit)
        .offset(offset)
    )
    
    result = await db.execute(stmt)
    appointments = result.unique().scalars().all()
    
    count_stmt = select(func.count(Appointment.id)).where(Appointment.organization_id == org_id)
    total = await db.scalar(count_stmt) or 0
    
    return {
        "items": [
            {
                "id": str(a.id),
                "title": a.title,
                "service_type": a.service_type,
                "status": a.status.value,
                "start_time": a.start_time.isoformat() if a.start_time else None,
                "end_time": a.end_time.isoformat() if a.end_time else None,
                "google_meet_url": a.google_meet_url,
                "google_event_id": a.google_event_id,
                "notes": a.notes,
                "customer": {
                    "id": str(a.customer.id),
                    "name": a.customer.full_name,
                    "phone": a.customer.phone,
                    "email": a.customer.email,
                } if a.customer else None,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in appointments
        ],
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.get("/calls/{call_id}/transcript")
async def get_call_transcript(
    call_id: UUID,
    org_id: UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Fetch full transcript and dialogue turns for a specific call."""
    stmt = (
        select(Transcript)
        .join(Call, Call.id == Transcript.call_id)
        .where(Call.id == call_id, Call.organization_id == org_id)
    )
    res = await db.execute(stmt)
    transcript = res.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found for this call.")

    return {
        "id": str(transcript.id),
        "call_id": str(transcript.call_id),
        "summary": transcript.summary,
        "sentiment": transcript.sentiment.value if transcript.sentiment else None,
        "turns": transcript.turns or [],
        "created_at": transcript.created_at.isoformat() if transcript.created_at else None,
    }


@router.get("/stats")
async def get_dashboard_stats(
    org_id: UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    """
    Fetch high-level metrics, 7-day conversation volume, conversion funnel,
    and real trend percentages dynamically from PostgreSQL.
    """
    now = datetime.now(timezone.utc)
    seven_days_ago = now - timedelta(days=7)
    fourteen_days_ago = now - timedelta(days=14)

    try:
        # 1. Total counts
        total_calls = await db.scalar(
            select(func.count(Call.id)).where(Call.organization_id == org_id)
        ) or 0
        total_leads = await db.scalar(
            select(func.count(LeadProfile.id)).where(LeadProfile.organization_id == org_id)
        ) or 0
        qualified_leads = await db.scalar(
            select(func.count(LeadProfile.id)).where(
                LeadProfile.organization_id == org_id,
                LeadProfile.is_qualified == True
            )
        ) or 0
        total_appointments = await db.scalar(
            select(func.count(Appointment.id)).where(Appointment.organization_id == org_id)
        ) or 0

        # 2. Dynamic Trend Calculation (Last 7 days vs previous 7 days)
        calls_current_7d = await db.scalar(
            select(func.count(Call.id)).where(
                Call.organization_id == org_id,
                Call.created_at >= seven_days_ago
            )
        ) or 0
        calls_prev_7d = await db.scalar(
            select(func.count(Call.id)).where(
                Call.organization_id == org_id,
                Call.created_at >= fourteen_days_ago,
                Call.created_at < seven_days_ago
            )
        ) or 0

        leads_current_7d = await db.scalar(
            select(func.count(LeadProfile.id)).where(
                LeadProfile.organization_id == org_id,
                LeadProfile.created_at >= seven_days_ago
            )
        ) or 0
        leads_prev_7d = await db.scalar(
            select(func.count(LeadProfile.id)).where(
                LeadProfile.organization_id == org_id,
                LeadProfile.created_at >= fourteen_days_ago,
                LeadProfile.created_at < seven_days_ago
            )
        ) or 0

        def calc_trend_str(curr: int, prev: int) -> str:
            if prev == 0:
                return f"+{curr * 100}%" if curr > 0 else "0%"
            pct = round(((curr - prev) / prev) * 100)
            return f"+{pct}%" if pct >= 0 else f"{pct}%"

        calls_trend = calc_trend_str(calls_current_7d, calls_prev_7d)
        leads_trend = calc_trend_str(leads_current_7d, leads_prev_7d)

        # 3. 7-Day Daily Volume (Aggregated in 2 group-by queries instead of 14 sequential queries)
        call_rows = await db.execute(
            select(func.date_trunc('day', Call.created_at).label('day'), func.count(Call.id))
            .where(Call.organization_id == org_id, Call.created_at >= seven_days_ago)
            .group_by('day')
        )
        call_counts_by_date = {row[0].strftime("%Y-%m-%d"): row[1] for row in call_rows.all() if row[0]}

        lead_rows = await db.execute(
            select(func.date_trunc('day', LeadProfile.created_at).label('day'), func.count(LeadProfile.id))
            .where(LeadProfile.organization_id == org_id, LeadProfile.created_at >= seven_days_ago)
            .group_by('day')
        )
        lead_counts_by_date = {row[0].strftime("%Y-%m-%d"): row[1] for row in lead_rows.all() if row[0]}

        daily_volume = []
        for i in range(6, -1, -1):
            day_dt = now - timedelta(days=i)
            d_str = day_dt.strftime("%Y-%m-%d")
            daily_volume.append({
                "date": d_str,
                "day": day_dt.strftime("%a"),
                "calls": call_counts_by_date.get(d_str, 0),
                "leads": lead_counts_by_date.get(d_str, 0),
            })

        # 4. Conversion Funnel
        conv_rate = round((total_appointments / total_calls * 100), 1) if total_calls > 0 else 0.0
        qual_rate = round((qualified_leads / total_leads * 100), 1) if total_leads > 0 else 0.0

        funnel = {
            "conversations": total_calls,
            "leads": total_leads,
            "qualified": qualified_leads,
            "booked": total_appointments,
            "booking_conversion_rate": conv_rate,
            "qualification_rate": qual_rate,
        }

        return {
            "total_calls": total_calls,
            "total_leads": total_leads,
            "qualified_leads": qualified_leads,
            "total_appointments": total_appointments,
            "trends": {
                "calls": calls_trend,
                "leads": leads_trend,
                "qualification": f"{qual_rate}%",
                "appointments": f"{conv_rate}%"
            },
            "daily_volume": daily_volume,
            "funnel": funnel,
        }
    except Exception as e:
        return {
            "total_calls": 0,
            "total_leads": 0,
            "qualified_leads": 0,
            "total_appointments": 0,
            "trends": {"calls": "0%", "leads": "0%", "qualification": "0%", "appointments": "0%"},
            "daily_volume": [],
            "funnel": {"conversations": 0, "leads": 0, "qualified": 0, "booked": 0, "booking_conversion_rate": 0.0, "qualification_rate": 0.0},
            "error": str(e)
        }

