"""Versioned API v1 router."""

from fastapi import APIRouter

from revdesk_api.api.v1.endpoints.health import v1_health_router

api_v1_router = APIRouter()
api_v1_router.include_router(v1_health_router)
