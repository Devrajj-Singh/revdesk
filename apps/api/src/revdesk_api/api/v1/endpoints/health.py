"""Liveness, readiness, and API v1 health endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from revdesk_api import __version__
from revdesk_api.core.config import Settings, get_settings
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
async def get_ready(settings: Settings = Depends(get_settings)) -> ReadinessResponse:
    """Report implemented M0 initialization checks accurately.

    Database connectivity and Supabase JWKS checks belong to Milestone M1 and are
    explicitly reported as ``not_implemented`` rather than falsely returning ``ok``.
    """
    checks = {
        "configuration": ReadinessCheck(
            status="ok",
            detail="Application settings validated.",
        ),
        "database": ReadinessCheck(
            status="not_implemented",
            detail="Database connectivity check deferred to Milestone M1.",
        ),
        "auth": ReadinessCheck(
            status="not_implemented",
            detail="Supabase JWT/JWKS verification deferred to Milestone M1.",
        ),
    }
    return ReadinessResponse(
        status="ready",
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
