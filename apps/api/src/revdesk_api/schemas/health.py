"""Schemas for liveness, readiness, and API version health endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness response returned by GET /health."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp: datetime


class ReadinessCheck(BaseModel):
    """Individual readiness check status without leaking internal credentials."""

    status: Literal["ok", "not_implemented", "unavailable"]
    detail: str


class ReadinessResponse(BaseModel):
    """Readiness response returned by GET /ready."""

    status: Literal["ready", "not_ready"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    checks: dict[str, ReadinessCheck]


class ApiV1HealthResponse(BaseModel):
    """Versioned API health response returned by GET /api/v1/health."""

    status: Literal["ok"]
    api_version: Literal["v1"]
    service: str
    version: str
    environment: str
    timestamp: datetime
