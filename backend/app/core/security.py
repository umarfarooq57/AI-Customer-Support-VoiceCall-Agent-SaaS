"""
Inbound Voice Agent — Security utilities.
Handles ElevenLabs webhook HMAC-SHA256 signature verification.

ElevenLabs sends the signature as:
  ElevenLabs-Signature: t=<unix_ts>,v0=<hex_digest>

We must:
  1. Extract timestamp and signature from the header
  2. Build the signed payload: "<timestamp>.<raw_body>"
  3. Compare HMAC-SHA256 against v0 hex digest
  4. (Optional) Reject if timestamp is too old — replay attack protection
"""
import hashlib
import hmac
import time

from fastapi import HTTPException, Request


# Maximum age (seconds) we accept for a webhook payload. Guards against replays.
_SIGNATURE_MAX_AGE_SECONDS = 300  # 5 minutes


async def verify_elevenlabs_webhook(request: Request) -> dict:
    """
    Verify HMAC-SHA256 signature from ElevenLabs post-call webhook.

    Header format: "t=<unix_timestamp>,v0=<hex_signature>"

    Raises HTTPException(401) on any verification failure.
    Returns parsed header parts on success.
    """
    from app.config import settings

    raw_header = request.headers.get("ElevenLabs-Signature", "")
    if not raw_header:
        raise HTTPException(status_code=401, detail="Missing ElevenLabs-Signature header")

    # Parse "t=1234567890,v0=abcdef..."
    parts: dict[str, str] = {}
    for part in raw_header.split(","):
        if "=" in part:
            key, _, value = part.partition("=")
            parts[key.strip()] = value.strip()

    timestamp = parts.get("t")
    v0_signature = parts.get("v0")

    if not timestamp or not v0_signature:
        raise HTTPException(
            status_code=401,
            detail="Malformed ElevenLabs-Signature header (expected t=...,v0=...)",
        )

    # Replay-attack protection
    try:
        ts_int = int(timestamp)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid timestamp in signature header")

    age = abs(time.time() - ts_int)
    if age > _SIGNATURE_MAX_AGE_SECONDS:
        raise HTTPException(
            status_code=401,
            detail=f"Webhook signature expired (age={age:.0f}s, max={_SIGNATURE_MAX_AGE_SECONDS}s)",
        )

    # Compute expected HMAC
    body = await request.body()
    signed_payload = f"{timestamp}.".encode("utf-8") + body
    secret = settings.elevenlabs_webhook_secret.encode("utf-8")

    expected = hmac.new(secret, signed_payload, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, v0_signature):
        raise HTTPException(status_code=401, detail="Invalid ElevenLabs webhook signature")

    return {"timestamp": ts_int, "v0": v0_signature}


# ===========================================================================
# Password Hashing & JWT Authentication
# ===========================================================================
from datetime import datetime, timezone, timedelta
from typing import Any, Optional
from jose import JWTError, jwt
import bcrypt
from app.config import settings


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against the stored bcrypt hash."""
    try:
        pw_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    pw_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def create_access_token(data: dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generate a signed JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded_jwt


def create_refresh_token(data: dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generate a signed JWT refresh token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_expire_days)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded_jwt


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid or expired token: {str(e)}")

