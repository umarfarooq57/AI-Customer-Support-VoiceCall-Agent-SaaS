"""
Inbound Voice Agent — Authentication & Organization Service
AUTOMATE · QUALIFY · BOOK · GROW

Provides business owner registration, login, JWT token issuance,
organization onboarding, and tenant resolution.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from app.models import Organization, User, UserRole, Agent, BusinessType, AgentStatus
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    decode_token,
)

logger = structlog.get_logger()


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def register_organization(
        self,
        org_name: str,
        full_name: str,
        email: str,
        password: str,
        business_type: str = "general",
        timezone_str: str = "UTC",
    ) -> dict:
        """
        Creates a new Organization, Admin User, and default Voice Agent.
        """
        email_clean = email.strip().lower()

        # Check if user with this email already exists
        existing_user = await self.db.execute(select(User).where(User.email == email_clean))
        if existing_user.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email already exists.",
            )

        # 1. Create Organization with collision-resistant unique slug
        import uuid as _uuid_mod
        base_slug = "".join(c if c.isalnum() else "-" for c in org_name.lower()).strip("-")[:60]
        slug_check = await self.db.execute(select(Organization.id).where(Organization.slug == base_slug))
        if slug_check.scalar_one_or_none():
            slug = f"{base_slug}-{_uuid_mod.uuid4().hex[:6]}"
        else:
            slug = base_slug

        try:
            b_type = BusinessType(business_type)
        except ValueError:
            b_type = BusinessType.general

        org = Organization(
            name=org_name,
            slug=slug,
            business_type=b_type,
            timezone=timezone_str,
            working_hours={
                "mon": {"start": "09:00", "end": "17:00"},
                "tue": {"start": "09:00", "end": "17:00"},
                "wed": {"start": "09:00", "end": "17:00"},
                "thu": {"start": "09:00", "end": "17:00"},
                "fri": {"start": "09:00", "end": "17:00"},
            },
        )
        self.db.add(org)
        await self.db.flush()

        # 2. Create Admin User
        user = User(
            organization_id=org.id,
            email=email_clean,
            full_name=full_name,
            hashed_password=get_password_hash(password),
            role=UserRole.admin,
            is_active=True,
        )
        self.db.add(user)
        await self.db.flush()

        # 3. Create Default Voice Agent for the Organization
        default_agent = Agent(
            organization_id=org.id,
            name=f"{org_name} Support Agent",
            elevenlabs_agent_id=f"agent_{str(org.id)[:8]}",
            business_type=b_type,
            first_message=f"Hello! Thank you for calling {org_name}. How can I assist you today?",
            system_prompt=(
                f"You are the virtual customer support assistant for {org_name}. "
                "Be polite, professional, and helpful. You can answer questions, qualify customer leads, "
                "and book appointments during regular working hours."
            ),
            status=AgentStatus.active,
        )
        self.db.add(default_agent)
        await self.db.commit()
        await self.db.refresh(user)
        await self.db.refresh(org)

        # 4. Generate JWT tokens
        token_payload = {
            "sub": str(user.id),
            "email": user.email,
            "org_id": str(org.id),
            "role": user.role.value,
        }
        access_token = create_access_token(token_payload)
        refresh_token = create_refresh_token(token_payload)

        logger.info("organization_registered", org_id=str(org.id), org_name=org.name, admin_email=user.email)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role.value,
            },
            "organization": {
                "id": str(org.id),
                "name": org.name,
                "timezone": org.timezone,
            },
        }

    async def authenticate_user(self, email: str, password: str) -> dict:
        """
        Verifies credentials and returns access and refresh tokens.
        """
        email_clean = email.strip().lower()
        stmt = select(User).where(User.email == email_clean)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password.",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is deactivated.",
            )

        # Fetch org info
        org = await self.db.get(Organization, user.organization_id)

        # Update last login timestamp
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.commit()

        token_payload = {
            "sub": str(user.id),
            "email": user.email,
            "org_id": str(user.organization_id),
            "role": user.role.value,
        }
        access_token = create_access_token(token_payload)
        refresh_token = create_refresh_token(token_payload)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role.value,
            },
            "organization": {
                "id": str(org.id) if org else str(user.organization_id),
                "name": org.name if org else "Default",
                "timezone": org.timezone if org else "UTC",
            },
        }

    async def refresh_access_token(self, refresh_token: str) -> dict:
        """
        Validates refresh token and returns a new access token.
        """
        payload = decode_token(refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type for refresh.",
            )

        user_id = payload.get("sub")
        user = await self.db.get(User, UUID(user_id))
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive.",
            )

        new_access_token = create_access_token({
            "sub": str(user.id),
            "email": user.email,
            "org_id": str(user.organization_id),
            "role": user.role.value,
        })

        return {
            "access_token": new_access_token,
            "token_type": "bearer",
        }
