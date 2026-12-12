"""Workspace lifecycle, membership management, and workspace invitation endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.core.config import Settings, get_settings
from revdesk_api.core.permissions import Permission
from revdesk_api.db.session import get_db_session
from revdesk_api.dependencies.auth import get_current_principal
from revdesk_api.dependencies.permissions import require_workspace_permission
from revdesk_api.dependencies.workspace import WorkspaceContext, get_workspace_context
from revdesk_api.integrations.supabase_admin import (
    InvitationDispatcher,
    SupabaseInvitationDispatcher,
)
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.workspaces import (
    InvitationCreateRequest,
    InvitationCreateResponse,
    InvitationResponse,
    MemberUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceMemberResponse,
    WorkspaceMembershipSummary,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from revdesk_api.services.workspaces import InvitationService, WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def get_invitation_dispatcher(
    settings: Settings = Depends(get_settings),
) -> InvitationDispatcher:
    """Dependency returning the server-side Supabase Auth invitation dispatcher."""
    return SupabaseInvitationDispatcher(settings=settings)


@router.get(
    "",
    response_model=list[WorkspaceMembershipSummary],
    summary="List accessible workspaces",
)
async def list_workspaces(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceMembershipSummary]:
    """Return workspaces where the authenticated user holds an active membership."""
    return await WorkspaceService(session).list_workspaces(principal)


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create workspace",
)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    """Atomically create a workspace and assign the creator as active owner."""
    return await WorkspaceService(session).create_workspace(principal, payload)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Get workspace detail",
)
async def get_workspace(
    context: WorkspaceContext = Depends(get_workspace_context),
) -> WorkspaceResponse:
    """Return workspace metadata after verifying active membership."""
    return await WorkspaceService(context.session).get_workspace_detail(context)


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Update workspace settings",
)
async def update_workspace(
    payload: WorkspaceUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_permission(Permission.WORKSPACE_SETTINGS_UPDATE)
    ),
) -> WorkspaceResponse:
    """Update workspace name or default currency (owner/admin only)."""
    return await WorkspaceService(context.session).update_workspace(context, payload)


@router.get(
    "/{workspace_id}/members",
    response_model=list[WorkspaceMemberResponse],
    summary="List workspace members",
)
async def list_workspace_members(
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBERS_READ)),
) -> list[WorkspaceMemberResponse]:
    """List workspace members with restricted co-member profile fields."""
    return await WorkspaceService(context.session).list_members(context)


@router.patch(
    "/{workspace_id}/members/{user_id}",
    response_model=WorkspaceMemberResponse,
    summary="Update member role or status",
)
async def update_workspace_member(
    user_id: UUID,
    payload: MemberUpdateRequest,
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBERS_MANAGE)),
) -> WorkspaceMemberResponse:
    """Update a non-owner member's role or status (owner/admin only)."""
    return await WorkspaceService(context.session).update_member(context, user_id, payload)


@router.delete(
    "/{workspace_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove workspace member",
)
async def remove_workspace_member(
    user_id: UUID,
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBERS_MANAGE)),
) -> Response:
    """Remove a non-owner member from the workspace (owner/admin only)."""
    await WorkspaceService(context.session).remove_member(context, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{workspace_id}/invitations",
    response_model=list[InvitationResponse],
    summary="List workspace invitations",
)
async def list_workspace_invitations(
    context: WorkspaceContext = Depends(
        require_workspace_permission(Permission.INVITATIONS_MANAGE)
    ),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
) -> list[InvitationResponse]:
    """List workspace invitations (owner/admin only)."""
    service = InvitationService(context.session, settings, dispatcher)
    return await service.list_invitations(context)


@router.post(
    "/{workspace_id}/invitations",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite teammate",
)
async def create_workspace_invitation(
    payload: InvitationCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_permission(Permission.INVITATIONS_MANAGE)
    ),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
) -> InvitationCreateResponse:
    """Create a hashed-token invitation and dispatch via Supabase Auth (owner/admin only)."""
    service = InvitationService(context.session, settings, dispatcher)
    return await service.create_invitation(context, payload)


@router.post(
    "/{workspace_id}/invitations/{invitation_id}/revoke",
    response_model=InvitationResponse,
    summary="Revoke pending invitation",
)
@router.delete(
    "/{workspace_id}/invitations/{invitation_id}",
    response_model=InvitationResponse,
    include_in_schema=False,
)
async def revoke_workspace_invitation(
    invitation_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_permission(Permission.INVITATIONS_MANAGE)
    ),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
) -> InvitationResponse:
    """Revoke a pending workspace invitation (owner/admin only)."""
    service = InvitationService(context.session, settings, dispatcher)
    return await service.revoke_invitation(context, invitation_id)


@router.post(
    "/{workspace_id}/invitations/{invitation_id}/resend",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Reissue invitation with a fresh token",
)
async def resend_workspace_invitation(
    invitation_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_permission(Permission.INVITATIONS_MANAGE)
    ),
    settings: Settings = Depends(get_settings),
    dispatcher: InvitationDispatcher = Depends(get_invitation_dispatcher),
) -> InvitationCreateResponse:
    """Expire an existing pending/expired invitation and dispatch a fresh one (owner/admin only)."""
    service = InvitationService(context.session, settings, dispatcher)
    return await service.resend_invitation(context, invitation_id)
