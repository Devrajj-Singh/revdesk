"""Invitation discovery and acceptance endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.api.v1.endpoints.me import get_email_verifier
from revdesk_api.api.v1.endpoints.workspaces import get_invitation_dispatcher
from revdesk_api.core.config import Settings, get_settings
from revdesk_api.db.session import get_db_session
from revdesk_api.dependencies.auth import get_current_principal
from revdesk_api.integrations.supabase_admin import (
    EmailVerificationChecker,
    InvitationDispatcher,
)
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.workspaces import (
    InvitationAcceptRequest,
    InvitationAcceptResponse,
    PendingInvitationResponse,
)
from revdesk_api.services.workspaces import InvitationService

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.get(
    "/pending",
    response_model=list[PendingInvitationResponse],
    summary="List pending invitations for verified user",
)
async def list_my_pending_invitations(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
    email_verifier: EmailVerificationChecker = Depends(get_email_verifier),
) -> list[PendingInvitationResponse]:
    """List pending workspace invitations matching the authoritatively verified Auth email."""
    service = InvitationService(session, settings, dispatcher, email_verifier=email_verifier)
    return await service.list_pending_for_me(principal)


@router.post(
    "/accept",
    response_model=InvitationAcceptResponse,
    summary="Accept workspace invitation",
)
async def accept_invitation(
    payload: InvitationAcceptRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
    email_verifier: EmailVerificationChecker = Depends(get_email_verifier),
) -> InvitationAcceptResponse:
    """Accept a pending invitation matching the authoritatively verified Auth email."""
    service = InvitationService(session, settings, dispatcher, email_verifier=email_verifier)
    return await service.accept_invitation(principal, payload.token)


@router.post(
    "/{invitation_id}/accept",
    response_model=InvitationAcceptResponse,
    summary="Accept pending invitation by ID",
)
async def accept_invitation_by_id(
    invitation_id: UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
    email_verifier: EmailVerificationChecker = Depends(get_email_verifier),
) -> InvitationAcceptResponse:
    """Accept a pending invitation scoped to the authoritatively verified Auth email."""
    service = InvitationService(session, settings, dispatcher, email_verifier=email_verifier)
    return await service.accept_invitation_by_id(principal, invitation_id)
