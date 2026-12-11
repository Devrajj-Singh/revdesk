"""Centralized Role-Based Access Control (RBAC) permission matrix and policies."""

from enum import StrEnum
from uuid import UUID

from revdesk_api.core.exceptions import AppError


class WorkspaceRole(StrEnum):
    """Allowed workspace membership roles."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    SALES_REP = "sales_rep"


class InvitableRole(StrEnum):
    """Roles permitted on workspace invitations (owner cannot be invited)."""

    ADMIN = "admin"
    MANAGER = "manager"
    SALES_REP = "sales_rep"


class MembershipStatus(StrEnum):
    """Allowed workspace membership statuses."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class InvitationStatus(StrEnum):
    """Allowed workspace invitation statuses."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    REVOKED = "revoked"


class Permission(StrEnum):
    """Capabilities governed by the baseline RevDesk RBAC permission matrix."""

    RECORDS_READ_ALL = "records:read_all"
    RECORDS_READ_OWN = "records:read_own"
    RECORDS_CREATE = "records:create"
    RECORDS_EDIT_ANY = "records:edit_any"
    RECORDS_EDIT_OWN = "records:edit_own"
    LEADS_ASSIGN = "leads:assign"
    MEMBERS_READ = "members:read"
    MEMBERS_MANAGE = "members:manage"
    ROLES_CHANGE = "roles:change"
    INVITATIONS_MANAGE = "invitations:manage"
    WORKSPACE_SETTINGS_UPDATE = "workspace:settings_update"
    WORKSPACE_DELETE = "workspace:delete"
    PIPELINE_STAGES_CONFIGURE = "pipeline_stages:configure"
    ANALYTICS_VIEW_TEAM = "analytics:view_team"
    ANALYTICS_VIEW_OWN = "analytics:view_own"
    INTEGRATIONS_MANAGE = "integrations:manage"


ROLE_PERMISSIONS: dict[WorkspaceRole, frozenset[Permission]] = {
    WorkspaceRole.OWNER: frozenset(Permission),
    WorkspaceRole.ADMIN: frozenset(
        {
            Permission.RECORDS_READ_ALL,
            Permission.RECORDS_READ_OWN,
            Permission.RECORDS_CREATE,
            Permission.RECORDS_EDIT_ANY,
            Permission.RECORDS_EDIT_OWN,
            Permission.LEADS_ASSIGN,
            Permission.MEMBERS_READ,
            Permission.MEMBERS_MANAGE,
            Permission.ROLES_CHANGE,
            Permission.INVITATIONS_MANAGE,
            Permission.WORKSPACE_SETTINGS_UPDATE,
            Permission.PIPELINE_STAGES_CONFIGURE,
            Permission.ANALYTICS_VIEW_TEAM,
            Permission.ANALYTICS_VIEW_OWN,
            Permission.INTEGRATIONS_MANAGE,
        }
    ),
    WorkspaceRole.MANAGER: frozenset(
        {
            Permission.RECORDS_READ_ALL,
            Permission.RECORDS_READ_OWN,
            Permission.RECORDS_CREATE,
            Permission.RECORDS_EDIT_ANY,
            Permission.RECORDS_EDIT_OWN,
            Permission.LEADS_ASSIGN,
            Permission.MEMBERS_READ,
            Permission.ANALYTICS_VIEW_TEAM,
            Permission.ANALYTICS_VIEW_OWN,
        }
    ),
    WorkspaceRole.SALES_REP: frozenset(
        {
            Permission.RECORDS_READ_OWN,
            Permission.RECORDS_CREATE,
            Permission.RECORDS_EDIT_OWN,
            Permission.MEMBERS_READ,
            Permission.ANALYTICS_VIEW_OWN,
        }
    ),
}


def parse_workspace_role(value: str) -> WorkspaceRole:
    """Parse a workspace role string strictly."""
    try:
        return WorkspaceRole(value)
    except ValueError as exc:
        raise AppError(
            code="invalid_role",
            message="Unsupported workspace role",
            status_code=422,
        ) from exc


def has_permission(role: WorkspaceRole | str, permission: Permission) -> bool:
    """Return True if ``role`` grants ``permission``."""
    parsed = role if isinstance(role, WorkspaceRole) else parse_workspace_role(role)
    return permission in ROLE_PERMISSIONS[parsed]


def require_permission(role: WorkspaceRole | str, permission: Permission) -> None:
    """Enforce ``permission`` for ``role``, raising 403 Forbidden if denied."""
    if not has_permission(role, permission):
        raise AppError(
            code="forbidden",
            message="You do not have permission to perform this action",
            status_code=403,
        )


def validate_invitation_role(role: WorkspaceRole | str) -> InvitableRole:
    """Ensure invitations can only assign admin, manager, or sales_rep."""
    value = role.value if isinstance(role, WorkspaceRole) else role
    try:
        return InvitableRole(value)
    except ValueError as exc:
        raise AppError(
            code="invalid_invitation_role",
            message="Invitations cannot assign the owner role",
            status_code=422,
        ) from exc


def validate_member_role_change(
    *,
    actor_user_id: UUID,
    actor_role: WorkspaceRole,
    target_user_id: UUID,
    target_current_role: WorkspaceRole,
    target_new_role: WorkspaceRole,
) -> None:
    """Enforce RBAC and owner-immutability rules when changing a member's role."""
    require_permission(actor_role, Permission.ROLES_CHANGE)

    if actor_user_id == target_user_id:
        raise AppError(
            code="cannot_modify_own_role",
            message="Members cannot change their own workspace role",
            status_code=403,
        )

    if target_current_role == WorkspaceRole.OWNER:
        raise AppError(
            code="owner_role_immutable",
            message="The workspace owner role cannot be modified",
            status_code=403,
        )

    if target_new_role == WorkspaceRole.OWNER:
        raise AppError(
            code="owner_role_immutable",
            message="Workspace ownership cannot be assigned through member management",
            status_code=403,
        )


def validate_member_status_or_removal(
    *,
    actor_user_id: UUID,
    actor_role: WorkspaceRole,
    target_user_id: UUID,
    target_current_role: WorkspaceRole,
) -> None:
    """Enforce RBAC and last-owner protection when suspending or removing a member."""
    require_permission(actor_role, Permission.MEMBERS_MANAGE)

    if target_current_role == WorkspaceRole.OWNER:
        raise AppError(
            code="cannot_modify_owner_membership",
            message="The workspace owner membership cannot be suspended or removed",
            status_code=403,
        )

    if actor_user_id == target_user_id:
        raise AppError(
            code="cannot_modify_own_membership",
            message="Administrators cannot suspend or remove their own membership",
            status_code=403,
        )


def can_access_record(
    *,
    role: WorkspaceRole,
    actor_user_id: UUID,
    owner_user_id: UUID | None,
    created_by: UUID | None = None,
    write: bool = False,
) -> bool:
    """Object-level ownership policy foundation for CRM records (M2+)."""
    broad_permission = Permission.RECORDS_EDIT_ANY if write else Permission.RECORDS_READ_ALL
    if has_permission(role, broad_permission):
        return True

    own_permission = Permission.RECORDS_EDIT_OWN if write else Permission.RECORDS_READ_OWN
    if not has_permission(role, own_permission):
        return False

    return actor_user_id in {owner_user_id, created_by}
