"""
Inbound Voice Agent — Authentication & Organization Management Endpoints
AUTOMATE · QUALIFY · BOOK · GROW

Includes:
- Business registration & onboarding (creates Org + Admin User + Default Voice Agent)
- User login (returns JWT tokens)
- Token refresh
- Current user profile (/me)
- Google Calendar OAuth consent & callback
"""
import urllib.parse
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import structlog

from app.database import get_db
from app.models import Organization, User
from app.config import settings
from app.services.auth_service import AuthService
from app.api.deps import get_current_user, get_current_org_id

logger = structlog.get_logger()
router = APIRouter(prefix="/auth", tags=["Auth"])


# ---------------------------------------------------------------------------
# Request & Response Schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    organization_name: str
    full_name: str
    email: EmailStr
    password: str
    business_type: Optional[str] = "general"
    timezone: Optional[str] = "UTC"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


# ---------------------------------------------------------------------------
# Authentication Endpoints
# ---------------------------------------------------------------------------

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Register a new business organization, admin user, and initial voice agent.
    """
    if len(payload.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long.",
        )
    auth_service = AuthService(db)
    result = await auth_service.register_organization(
        org_name=payload.organization_name,
        full_name=payload.full_name,
        email=str(payload.email),
        password=payload.password,
        business_type=payload.business_type or "general",
        timezone_str=payload.timezone or "UTC",
    )
    return result


@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Log in with email and password to receive JWT access and refresh tokens.
    """
    auth_service = AuthService(db)
    return await auth_service.authenticate_user(
        email=str(payload.email),
        password=payload.password,
    )


@router.post("/refresh")
async def refresh_token(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """
    Exchange a valid refresh token for a new access token.
    """
    auth_service = AuthService(db)
    return await auth_service.refresh_access_token(payload.refresh_token)


@router.get("/me")
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch the currently authenticated user profile and associated organization.
    """
    org = await db.get(Organization, current_user.organization_id)
    return {
        "user": {
            "id": str(current_user.id),
            "email": current_user.email,
            "full_name": current_user.full_name,
            "role": current_user.role.value,
            "is_active": current_user.is_active,
        },
        "organization": {
            "id": str(org.id) if org else str(current_user.organization_id),
            "name": org.name if org else "Default",
            "timezone": org.timezone if org else "UTC",
            "business_type": org.business_type.value if (org and org.business_type) else "general",
            "plan": org.plan if org else "starter",
        },
    }


# ---------------------------------------------------------------------------
# Google Calendar OAuth Integration
# ---------------------------------------------------------------------------

@router.get("/google/login")
async def google_login(
    org_id: Optional[str] = None,
):
    """Redirects the user to the Google OAuth consent screen."""
    client_id = settings.google_client_id
    redirect_uri = settings.google_redirect_uri
    if not client_id or not redirect_uri:
        raise HTTPException(status_code=500, detail="Google Client ID or Redirect URI not configured.")

    scope = "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.readonly"

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope,
        "access_type": "offline",
        "prompt": "consent",
        "state": org_id or "",
    }

    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urllib.parse.urlencode(params)}"
    return RedirectResponse(url)


@router.get("/google/callback")
async def google_callback(
    code: str,
    state: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Handles the Google OAuth callback and stores the refresh token for the organization."""
    client_id = settings.google_client_id
    client_secret = settings.google_client_secret
    redirect_uri = settings.google_redirect_uri

    # Exchange code for tokens
    token_url = "https://oauth2.googleapis.com/token"
    payload = {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(token_url, data=payload)
        if resp.status_code != 200:
            logger.error("google_oauth_error", error=resp.text)
            raise HTTPException(status_code=400, detail="Failed to get tokens from Google.")

        data = resp.json()

    refresh_token = data.get("refresh_token")
    if not refresh_token:
        logger.warning("google_oauth_no_refresh_token")

    # Determine target org
    target_org_id = None
    if state:
        try:
            target_org_id = UUID(state)
        except ValueError:
            pass

    if target_org_id:
        org = await db.get(Organization, target_org_id)
    else:
        # Fallback to first org in DB
        from sqlalchemy import select
        res = await db.execute(select(Organization).limit(1))
        org = res.scalar_one_or_none()

    if not org:
        raise HTTPException(status_code=404, detail="Organization not found to attach calendar.")

    if refresh_token:
        org.google_calendar_credentials = {
            "refresh_token": refresh_token
        }
        await db.commit()

    return {"message": f"Google Calendar connected successfully for {org.name}! You can close this window."}
