"""Authenticated user profile and workspace membership summary endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.db.session import get_db_session
from revdesk_api.dependencies.auth import get_current_principal
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.workspaces import MeResponse, ProfileResponse, ProfileUpdateRequest
from revdesk_api.services.workspaces import ProfileService

router = APIRouter(tags=["identity"])


@router.get("/me", response_model=MeResponse, summary="Get current authenticated profile")
async def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    """Return the verified user's synced profile and active workspace memberships."""
    return await ProfileService(session).get_me(principal)


@router.patch("/me", response_model=ProfileResponse, summary="Update own profile")
async def update_me(
    payload: ProfileUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProfileResponse:
    """Update the authenticated user's display name or avatar URL."""
    return await ProfileService(session).update_my_profile(principal, payload)
