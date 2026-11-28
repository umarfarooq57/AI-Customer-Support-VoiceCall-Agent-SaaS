"""
Inbound Voice Agent — Application Configuration
AUTOMATE · QUALIFY · BOOK · GROW

Loads all environment variables via pydantic-settings.
"""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    # ------------------------------------------------------------------
    # App
    # ------------------------------------------------------------------
    app_env:        str = "development"
    app_name:       str = "Inbound Voice Agent"
    app_secret_key: str = "change-me-in-production"
    app_host:       str = "0.0.0.0"
    app_port:       int = 8000

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    database_url: str  # postgresql+asyncpg://user:pass@host:port/db

    # ------------------------------------------------------------------
    # ElevenLabs Conversational AI
    # ------------------------------------------------------------------
    elevenlabs_api_key:       str = ""
    elevenlabs_webhook_secret: str = "whsec_placeholder"  # replace with real value

    # ------------------------------------------------------------------
    # Gemini AI (Browser Voice Assistant)
    # ------------------------------------------------------------------
    gemini_api_key:  str = ""
    gemini_model:    str = "gemini-3.5-flash-lite"

    # ------------------------------------------------------------------
    # JWT Authentication
    # ------------------------------------------------------------------
    jwt_secret_key:                   str = "change-me-in-production"
    jwt_access_token_expire_minutes:  int = 15
    jwt_refresh_token_expire_days:    int = 30
    jwt_algorithm:                    str = "HS256"

    # ------------------------------------------------------------------
    # Encryption (for storing per-tenant API keys in DB)
    # ------------------------------------------------------------------
    encryption_master_key: str = "base64-encoded-32-byte-key"  # must be 32-byte base64

    # ------------------------------------------------------------------
    # Twilio (Phone & Telephony + SMS)
    # ------------------------------------------------------------------
    twilio_account_sid:  str = ""
    twilio_auth_token:   str = ""
    twilio_phone_number: str = ""  # e.g. "+12025551234"

    # ------------------------------------------------------------------
    # Resend (Email)
    # ------------------------------------------------------------------
    resend_api_key:    str = ""
    resend_from_email: str = "noreply@inboundvoiceagent.com"
    resend_from_name:  str = "Inbound Voice Agent"

    # ------------------------------------------------------------------
    # Google Calendar
    # ------------------------------------------------------------------
    google_client_id:     str = ""
    google_client_secret: str = ""
    google_redirect_uri:  str = "http://localhost:8000/api/v1/auth/google/callback"

    # ------------------------------------------------------------------
    # Airtable (CRM & Database)
    # ------------------------------------------------------------------
    airtable_api_key: str = ""
    airtable_base_id: str = ""

    # ------------------------------------------------------------------
    # Frontend
    # ------------------------------------------------------------------
    next_public_api_url: str = "http://localhost:8000/api/v1"

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
