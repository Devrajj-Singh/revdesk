"""Unit tests covering every capability in the centralized RBAC permission matrix."""

from uuid import uuid4

import pytest

from revdesk_api.core.exceptions import AppError
from revdesk_api.core.permissions import (
    Permission,
    WorkspaceRole,
    can_access_record,
    has_permission,
    require_permission,
    validate_invitation_role,
    validate_member_role_change,
    validate_member_status_or_removal,
)

EXPECTED_MATRIX: dict[Permission, set[WorkspaceRole]] = {
    Permission.RECORDS_READ_ALL: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.MANAGER},
    Permission.RECORDS_READ_OWN: set(WorkspaceRole),
    Permission.RECORDS_CREATE: set(WorkspaceRole),
    Permission.RECORDS_EDIT_ANY: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.MANAGER},
    Permission.RECORDS_EDIT_OWN: set(WorkspaceRole),
    Permission.LEADS_ASSIGN: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.MANAGER},
    Permission.MEMBERS_READ: set(WorkspaceRole),
    Permission.MEMBERS_MANAGE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.ROLES_CHANGE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.INVITATIONS_MANAGE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.WORKSPACE_SETTINGS_UPDATE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.PIPELINE_STAGES_CONFIGURE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.ANALYTICS_VIEW_TEAM: {
        WorkspaceRole.OWNER,
        WorkspaceRole.ADMIN,
        WorkspaceRole.MANAGER,
    },
    Permission.ANALYTICS_VIEW_OWN: set(WorkspaceRole),
    Permission.INTEGRATIONS_MANAGE: {WorkspaceRole.OWNER, WorkspaceRole.ADMIN},
    Permission.WORKSPACE_DELETE: {WorkspaceRole.OWNER},
}


@pytest.mark.parametrize("permission", list(Permission))
@pytest.mark.parametrize("role", list(WorkspaceRole))
def test_permission_matrix_allow_and_deny(role: WorkspaceRole, permission: Permission) -> None:
    """Verify every role against every capability in the baseline permission matrix."""
    expected_allowed = role in EXPECTED_MATRIX[permission]
    assert has_permission(role, permission) is expected_allowed

    if expected_allowed:
        require_permission(role, permission)
    else:
        with pytest.raises(AppError) as exc:
            require_permission(role, permission)
        assert exc.value.status_code == 403


def test_owner_role_immutability_and_anti_escalation() -> None:
    """Owner role cannot be changed, assigned via member management, or self-elevated."""
    owner_id = uuid4()
    admin_id = uuid4()
    rep_id = uuid4()

    # Admin can promote sales_rep -> manager.
    validate_member_role_change(
        actor_user_id=admin_id,
        actor_role=WorkspaceRole.ADMIN,
        target_user_id=rep_id,
        target_current_role=WorkspaceRole.SALES_REP,
        target_new_role=WorkspaceRole.MANAGER,
    )

    # Admin cannot change owner role.
    with pytest.raises(AppError) as exc_owner:
        validate_member_role_change(
            actor_user_id=admin_id,
            actor_role=WorkspaceRole.ADMIN,
            target_user_id=owner_id,
            target_current_role=WorkspaceRole.OWNER,
            target_new_role=WorkspaceRole.ADMIN,
        )
    assert exc_owner.value.status_code == 403

    # Admin/owner cannot promote a member to owner through ordinary endpoints.
    with pytest.raises(AppError) as exc_promote:
        validate_member_role_change(
            actor_user_id=owner_id,
            actor_role=WorkspaceRole.OWNER,
            target_user_id=rep_id,
            target_current_role=WorkspaceRole.SALES_REP,
            target_new_role=WorkspaceRole.OWNER,
        )
    assert exc_promote.value.status_code == 403

    # Admin cannot modify their own role.
    with pytest.raises(AppError) as exc_self:
        validate_member_role_change(
            actor_user_id=admin_id,
            actor_role=WorkspaceRole.ADMIN,
            target_user_id=admin_id,
            target_current_role=WorkspaceRole.ADMIN,
            target_new_role=WorkspaceRole.MANAGER,
        )
    assert exc_self.value.status_code == 403

    # Invitations cannot grant owner.
    with pytest.raises(AppError) as exc_invite:
        validate_invitation_role(WorkspaceRole.OWNER)
    assert exc_invite.value.status_code == 422

    # Owner cannot be removed or suspended.
    with pytest.raises(AppError) as exc_remove_owner:
        validate_member_status_or_removal(
            actor_user_id=admin_id,
            actor_role=WorkspaceRole.ADMIN,
            target_user_id=owner_id,
            target_current_role=WorkspaceRole.OWNER,
        )
    assert exc_remove_owner.value.status_code == 403


def test_object_level_record_access_foundation() -> None:
    """Sales reps only access own/assigned records; managers and above access any."""
    rep_id = uuid4()
    other_id = uuid4()

    assert (
        can_access_record(
            role=WorkspaceRole.SALES_REP,
            actor_user_id=rep_id,
            owner_user_id=rep_id,
            write=True,
        )
        is True
    )
    assert (
        can_access_record(
            role=WorkspaceRole.SALES_REP,
            actor_user_id=rep_id,
            owner_user_id=other_id,
            created_by=other_id,
            write=False,
        )
        is False
    )
    assert (
        can_access_record(
            role=WorkspaceRole.MANAGER,
            actor_user_id=rep_id,
            owner_user_id=other_id,
            write=True,
        )
        is True
    )
