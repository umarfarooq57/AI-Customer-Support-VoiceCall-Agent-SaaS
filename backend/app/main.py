"""
Inbound Voice Agent — FastAPI Application Entry Point
AUTOMATE · QUALIFY · BOOK · GROW

Turn incoming calls into qualified leads and booked appointments — automatically.

5-Step Workflow:
  1. Incoming Call      — Customer calls your business number (Twilio)
  2. AI Voice Agent     — Answers, qualifies, communicates in brand voice (ElevenLabs)
  3. Qualify Lead       — Collects name, email, phone, service, date/time
  4. Take Action        — Books appointment, updates CRM, sends confirmation
  5. Follow Up          — Summary email/SMS, call recording, follow-up workflow
"""
import logging
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings

# ---------------------------------------------------------------------------
# Structured logging configuration
# ---------------------------------------------------------------------------
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Application startup / shutdown lifecycle
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("inbound_voice_agent_starting", env=settings.app_env)
    yield
    logger.info("inbound_voice_agent_shutting_down")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Inbound Voice Agent API",
    description=(
        "AUTOMATE · QUALIFY · BOOK · GROW\n\n"
        "Turn incoming calls into qualified leads and booked appointments — automatically.\n\n"
        "**Key Cases:** Real Estate · Home Services · Healthcare · Medspa & Clinics · Agencies · Any Local Business"
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ---------------------------------------------------------------------------
# CORS Middleware
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_exception", path=request.url.path, method=request.method)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["System"])
async def health_check():
    """System health check endpoint."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": "1.0.0",
        "environment": settings.app_env,
        "tagline": "AUTOMATE · QUALIFY · BOOK · GROW",
    }


# ---------------------------------------------------------------------------
# API Routers  (imported after app to avoid circular imports)
# ---------------------------------------------------------------------------
from app.api.v1 import elevenlabs_api, webhooks, dashboard, chat, auth, settings_api  # noqa: E402

app.include_router(elevenlabs_api.router, prefix="/api/v1")
app.include_router(webhooks.router,       prefix="/api/v1")
app.include_router(webhooks.twilio_router, prefix="/api/v1")
app.include_router(dashboard.router,      prefix="/api/v1")
app.include_router(chat.router,           prefix="/api/v1")
app.include_router(auth.router,           prefix="/api/v1")
app.include_router(settings_api.router,   prefix="/api/v1")

# Future routers (added as each sprint completes):
# from app.api.v1 import auth, agents_mgmt, calls, leads, appointments, customers, settings_api
# app.include_router(auth.router,          prefix="/api/v1")
# app.include_router(agents_mgmt.router,   prefix="/api/v1")
# app.include_router(calls.router,         prefix="/api/v1")
# app.include_router(leads.router,         prefix="/api/v1")
# app.include_router(appointments.router,  prefix="/api/v1")
# app.include_router(customers.router,     prefix="/api/v1")
