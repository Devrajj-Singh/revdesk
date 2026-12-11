"""Liveness, readiness, and API v1 health endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text

from revdesk_api import __version__
from revdesk_api.core.config import Settings, get_settings
from revdesk_api.db.session import get_session_factory
from revdesk_api.schemas.health import (
    ApiV1HealthResponse,
    HealthResponse,
    ReadinessCheck,
    ReadinessResponse,
)

root_health_router = APIRouter(tags=["health"])
v1_health_router = APIRouter(tags=["health"])


@root_health_router.get("/health", response_model=HealthResponse, summary="Process liveness")
@root_health_router.get(
    "/health/live",
    response_model=HealthResponse,
    include_in_schema=False,
)
async def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return process liveness without requiring external service connections."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        timestamp=datetime.now(tz=UTC),
    )


@root_health_router.get("/ready", response_model=ReadinessResponse, summary="Service readiness")
@root_health_router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    include_in_schema=False,
)
async def get_ready(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ReadinessResponse:
    """Report configuration, database connectivity, and auth verification readiness."""
    if settings.database_url is None:
        db_check = ReadinessCheck(
            status="unavailable",
            detail="DATABASE_URL is not configured.",
        )
    else:
        try:
            factory = get_session_factory(settings)
            async with factory() as session:
                await session.execute(text("SELECT 1"))
            db_check = ReadinessCheck(
                status="ok",
                detail="PostgreSQL connection check succeeded.",
            )
        except Exception:
            db_check = ReadinessCheck(
                status="unavailable",
                detail="PostgreSQL connection check failed.",
            )

    auth_configured = bool(
        settings.resolved_jwt_issuer
        and (settings.resolved_jwks_url is not None or settings.hs256_enabled)
    )
    auth_check = (
        ReadinessCheck(
            status="ok",
            detail="JWT verification configuration is present.",
        )
        if auth_configured
        else ReadinessCheck(
            status="unavailable",
            detail="Supabase JWT verification settings are not configured.",
        )
    )

    checks = {
        "configuration": ReadinessCheck(
            status="ok",
            detail="Application settings validated.",
        ),
        "database": db_check,
        "auth": auth_check,
    }
    all_ready = db_check.status == "ok" and auth_check.status == "ok"
    if not all_ready and settings.app_env in {"staging", "production"}:
        response.status_code = 503

    return ReadinessResponse(
        status="ready" if all_ready else "not_ready",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        timestamp=datetime.now(tz=UTC),
        checks=checks,
    )


@v1_health_router.get(
    "/health",
    response_model=ApiV1HealthResponse,
    summary="API v1 health",
)
async def get_v1_health(settings: Settings = Depends(get_settings)) -> ApiV1HealthResponse:
    """Confirm the versioned API v1 router is mounted and responding."""
    return ApiV1HealthResponse(
        status="ok",
        api_version="v1",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        timestamp=datetime.now(tz=UTC),
    )
