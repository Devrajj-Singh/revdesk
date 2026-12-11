"""Workspace context dependency enforcing membership before tenant DB access."""

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Header, Path, Request
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.core.exceptions import AppError
from revdesk_api.core.permissions import MembershipStatus, WorkspaceRole, parse_workspace_role
from revdesk_api.db.session import get_db_session, set_transaction_context
from revdesk_api.dependencies.auth import get_current_principal
from revdesk_api.models.membership import WorkspaceMembership
from revdesk_api.models.workspace import Workspace
from revdesk_api.repositories.workspaces import WorkspaceRepository
from revdesk_api.schemas.auth import AuthenticatedPrincipal


@dataclass(frozen=True, slots=True)
class WorkspaceContext:
    """Validated authenticated principal + active workspace membership + transaction."""

    principal: AuthenticatedPrincipal
    workspace: Workspace
    membership: WorkspaceMembership
    role: WorkspaceRole
    session: AsyncSession


def _parse_workspace_header(x_workspace_id: str | None) -> UUID | None:
    if x_workspace_id is None or not x_workspace_id.strip():
        return None
    try:
        return UUID(x_workspace_id.strip())
    except ValueError as exc:
        raise AppError(
            code="invalid_workspace_header",
            message="X-Workspace-ID must be a valid UUID",
            status_code=400,
        ) from exc


async def get_workspace_context(
    request: Request,
    workspace_id: UUID = Path(...),
    x_workspace_id: str | None = Header(default=None, alias="X-Workspace-ID"),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db_session),
) -> WorkspaceContext:
    """Validate active membership for ``workspace_id`` and bind transaction-local RLS context.

    Does not trust ``X-Workspace-ID`` as proof of membership; if supplied, it must match
    the path ``workspace_id`` and membership is always verified in PostgreSQL.
    """
    header_workspace_id = _parse_workspace_header(x_workspace_id)
    if header_workspace_id is not None and header_workspace_id != workspace_id:
        raise AppError(
            code="workspace_header_mismatch",
            message="X-Workspace-ID does not match requested workspace",
            status_code=400,
        )

    async with session.begin():
        await set_transaction_context(session, user_id=principal.user_id, workspace_id=None)

        repo = WorkspaceRepository(session)
        membership = await repo.get_membership(
            workspace_id=workspace_id,
            user_id=principal.user_id,
        )
        if membership is None:
            raise AppError(
                code="forbidden",
                message="You do not have access to this workspace",
                status_code=403,
            )

        if membership.status != MembershipStatus.ACTIVE:
            raise AppError(
                code="membership_suspended",
                message="Your membership in this workspace is suspended",
                status_code=403,
            )

        await set_transaction_context(
            session,
            user_id=principal.user_id,
            workspace_id=workspace_id,
        )

        workspace = await repo.get_by_id(workspace_id)
        if workspace is None:
            raise AppError(
                code="not_found",
                message="Workspace not found",
                status_code=404,
            )

        role = parse_workspace_role(membership.role)
        request.state.workspace_id = str(workspace_id)

        return WorkspaceContext(
            principal=principal,
            workspace=workspace,
            membership=membership,
            role=role,
            session=session,
        )
