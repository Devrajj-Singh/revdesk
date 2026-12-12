"""Authenticated user profile and workspace membership summary endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.core.config import Settings, get_settings
from revdesk_api.db.session import get_db_session
from revdesk_api.dependencies.auth import get_current_principal
from revdesk_api.integrations.supabase_admin import (
    EmailVerificationChecker,
    SupabaseAdminUserVerifier,
)
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.workspaces import MeResponse, ProfileResponse, ProfileUpdateRequest
from revdesk_api.services.workspaces import ProfileService

router = APIRouter(tags=["identity"])


def get_email_verifier(
    settings: Settings = Depends(get_settings),
) -> EmailVerificationChecker:
    """Dependency returning the server-side Supabase Auth Admin user verifier."""
    return SupabaseAdminUserVerifier(settings=settings)


@router.get("/me", response_model=MeResponse, summary="Get current authenticated profile")
async def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    email_verifier: EmailVerificationChecker = Depends(get_email_verifier),
) -> MeResponse:
    """Return the verified user's synced profile, verification status, and active workspaces."""
    return await ProfileService(session, email_verifier=email_verifier).get_me(principal)


@router.patch("/me", response_model=ProfileResponse, summary="Update own profile")
async def update_me(
    payload: ProfileUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> ProfileResponse:
    """Update the authenticated user's display name or avatar URL."""
    return await ProfileService(session).update_my_profile(principal, payload)
