"""Versioned API v1 router."""

from fastapi import APIRouter

from revdesk_api.api.v1.endpoints.health import v1_health_router
from revdesk_api.api.v1.endpoints.invitations import router as invitations_router
from revdesk_api.api.v1.endpoints.leads import router as leads_router
from revdesk_api.api.v1.endpoints.me import router as me_router
from revdesk_api.api.v1.endpoints.workspaces import router as workspaces_router

api_v1_router = APIRouter()
api_v1_router.include_router(v1_health_router)
api_v1_router.include_router(me_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(leads_router)
api_v1_router.include_router(invitations_router)
