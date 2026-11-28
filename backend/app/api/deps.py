"""
Inbound Voice Agent — API Dependencies
AUTOMATE · QUALIFY · BOOK · GROW

Provides reusable FastAPI dependencies:
- Database session injection
- Current authenticated user resolution via JWT
- Organization / Tenant context resolution
"""
from typing import Optional
from uuid import UUID
from fastapi import Depends, HTTPException, Header, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import User, Organization
from app.core.security import decode_token

security_scheme = HTTPBearer(auto_error=False)

DEFAULT_FALLBACK_ORG_ID = UUID("11111111-1111-1111-1111-111111111111")


async def get_current_user_optional(
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """
    Extracts the user from the Bearer JWT token if present.
    Returns None if no token or invalid, without raising 401.
    """
    if not auth or not auth.credentials:
        return None
    try:
        payload = decode_token(auth.credentials)
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None
        user = await db.get(User, UUID(user_id_str))
        if user and user.is_active:
            return user
    except Exception:
        return None
    return None


async def get_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Extracts the user from the Bearer JWT token.
    Raises HTTPException(401) if not authenticated.
    """
    if not auth or not auth.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(auth.credentials)
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload is missing user identifier.",
        )
    user = await db.get(User, UUID(user_id_str))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )
    return user


async def get_current_org_id(
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_organization_id: Optional[str] = Header(None, alias="X-Organization-ID"),
    db: AsyncSession = Depends(get_db),
) -> UUID:
    """
    Resolves the organization ID in priority order:
    1. Authenticated user's organization_id
    2. 'X-Organization-ID' HTTP header (for API client or dashboard toggle)
    3. First organization found in database
    4. Fallback default test UUID
    """
    if current_user and current_user.organization_id:
        return current_user.organization_id

    if x_organization_id:
        try:
            return UUID(x_organization_id)
        except ValueError:
            pass

    # Dynamic fallback: check if any organization exists in DB
    try:
        result = await db.execute(select(Organization.id).limit(1))
        existing_org_id = result.scalar_one_or_none()
        if existing_org_id:
            return existing_org_id
    except Exception:
        pass

    return DEFAULT_FALLBACK_ORG_ID
