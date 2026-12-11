"""Transactional domain services for profiles, workspaces, memberships, and invitations."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.core.config import Settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.permissions import (
    InvitableRole,
    InvitationStatus,
    MembershipStatus,
    WorkspaceRole,
    parse_workspace_role,
    validate_invitation_role,
    validate_member_role_change,
    validate_member_status_or_removal,
)
from revdesk_api.core.security import (
    constant_time_equals,
    generate_invitation_token,
    hash_invitation_token,
)
from revdesk_api.db.session import set_transaction_context
from revdesk_api.dependencies.workspace import WorkspaceContext
from revdesk_api.integrations.supabase_admin import (
    EmailVerificationChecker,
    EmailVerificationUnavailableError,
    InvitationDeliveryError,
    InvitationDispatcher,
)
from revdesk_api.models.invitation import WorkspaceInvitation
from revdesk_api.models.profile import Profile
from revdesk_api.models.workspace import Workspace
from revdesk_api.repositories.workspaces import (
    InvitationRepository,
    ProfileRepository,
    WorkspaceRepository,
)
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.workspaces import (
    InvitationAcceptResponse,
    InvitationCreateRequest,
    InvitationCreateResponse,
    InvitationResponse,
    MemberUpdateRequest,
    MeResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceMemberResponse,
    WorkspaceMembershipSummary,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)


def _display_name_from_claims(principal: AuthenticatedPrincipal) -> str | None:
    user_meta = principal.claims.get("user_metadata")
    if isinstance(user_meta, dict):
        for key in ("display_name", "full_name", "name"):
            value = user_meta.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()[:120]
    if principal.email:
        return principal.email.split("@", 1)[0][:120]
    return None


def _to_workspace_response(
    workspace: Workspace,
    role: WorkspaceRole,
    status: MembershipStatus,
) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        default_currency=workspace.default_currency.strip(),
        role=role,
        status=status,
        created_by=workspace.created_by,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


def _to_invitation_response(invitation: WorkspaceInvitation) -> InvitationResponse:
    return InvitationResponse(
        id=invitation.id,
        workspace_id=invitation.workspace_id,
        email=invitation.email,
        role=InvitableRole(invitation.role),
        invited_by=invitation.invited_by,
        status=InvitationStatus(invitation.status),
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        revoked_at=invitation.revoked_at,
        created_at=invitation.created_at,
    )


class ProfileService:
    """Profile retrieval, synchronization, and self-update service."""

    def __init__(
        self,
        session: AsyncSession,
        email_verifier: EmailVerificationChecker | None = None,
    ) -> None:
        self._session = session
        self._email_verifier = email_verifier

    async def get_me(self, principal: AuthenticatedPrincipal) -> MeResponse:
        email_verified = False
        verification_status: Literal["verified", "unverified", "unavailable"] = "unavailable"

        if self._email_verifier is not None and principal.email:
            try:
                auth_status = await self._email_verifier.verify_user_email(
                    user_id=principal.user_id,
                    expected_email=principal.email,
                )
            except EmailVerificationUnavailableError:
                email_verified = False
                verification_status = "unavailable"
            else:
                if auth_status.email_verified and not auth_status.identity_mismatch:
                    email_verified = True
                    verification_status = "verified"
                else:
                    email_verified = False
                    verification_status = "unverified"

        async with self._session.begin():
            await set_transaction_context(
                self._session,
                user_id=principal.user_id,
                workspace_id=None,
            )
            profile_repo = ProfileRepository(self._session)
            workspace_repo = WorkspaceRepository(self._session)

            profile = await profile_repo.ensure_profile(
                user_id=principal.user_id,
                display_name=_display_name_from_claims(principal),
            )
            rows = await workspace_repo.list_active_for_user(principal.user_id)
            workspaces = [
                WorkspaceMembershipSummary(
                    workspace_id=workspace.id,
                    workspace_name=workspace.name,
                    workspace_slug=workspace.slug,
                    default_currency=workspace.default_currency.strip(),
                    role=parse_workspace_role(membership.role),
                    status=MembershipStatus(membership.status),
                    joined_at=membership.joined_at,
                )
                for workspace, membership in rows
            ]
            return MeResponse(
                user_id=principal.user_id,
                email=principal.email,
                email_verified=email_verified,
                email_verification_status=verification_status,
                profile=ProfileResponse.model_validate(profile),
                workspaces=workspaces,
            )

    async def update_my_profile(
        self,
        principal: AuthenticatedPrincipal,
        payload: ProfileUpdateRequest,
    ) -> ProfileResponse:
        fields_set = payload.model_fields_set
        async with self._session.begin():
            await set_transaction_context(
                self._session,
                user_id=principal.user_id,
                workspace_id=None,
            )
            profile_repo = ProfileRepository(self._session)
            profile = await profile_repo.ensure_profile(
                user_id=principal.user_id,
                display_name=_display_name_from_claims(principal),
            )
            updated = await profile_repo.update_profile(
                profile,
                display_name=payload.display_name,
                avatar_url=payload.avatar_url,
                update_display_name="display_name" in fields_set,
                update_avatar_url="avatar_url" in fields_set,
            )
            return ProfileResponse.model_validate(updated)


class WorkspaceService:
    """Atomic workspace creation, listing, switching, settings, and member management."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_workspaces(
        self,
        principal: AuthenticatedPrincipal,
    ) -> list[WorkspaceMembershipSummary]:
        async with self._session.begin():
            await set_transaction_context(
                self._session,
                user_id=principal.user_id,
                workspace_id=None,
            )
            repo = WorkspaceRepository(self._session)
            rows = await repo.list_active_for_user(principal.user_id)
            return [
                WorkspaceMembershipSummary(
                    workspace_id=workspace.id,
                    workspace_name=workspace.name,
                    workspace_slug=workspace.slug,
                    default_currency=workspace.default_currency.strip(),
                    role=parse_workspace_role(membership.role),
                    status=MembershipStatus(membership.status),
                    joined_at=membership.joined_at,
                )
                for workspace, membership in rows
            ]

    async def create_workspace(
        self,
        principal: AuthenticatedPrincipal,
        payload: WorkspaceCreateRequest,
    ) -> WorkspaceResponse:
        workspace_id = uuid4()
        try:
            async with self._session.begin():
                await set_transaction_context(
                    self._session,
                    user_id=principal.user_id,
                    workspace_id=workspace_id,
                )
                profile_repo = ProfileRepository(self._session)
                workspace_repo = WorkspaceRepository(self._session)

                await profile_repo.ensure_profile(
                    user_id=principal.user_id,
                    display_name=_display_name_from_claims(principal),
                )
                workspace = await workspace_repo.create_workspace(
                    workspace_id=workspace_id,
                    name=payload.name,
                    slug=payload.slug,
                    default_currency=payload.default_currency,
                    created_by=principal.user_id,
                )
                await workspace_repo.create_membership(
                    workspace_id=workspace_id,
                    user_id=principal.user_id,
                    role=WorkspaceRole.OWNER.value,
                    status=MembershipStatus.ACTIVE.value,
                )
        except IntegrityError as exc:
            raise AppError(
                code="slug_already_exists",
                message="A workspace with this slug already exists",
                status_code=409,
            ) from exc

        return _to_workspace_response(
            workspace,
            WorkspaceRole.OWNER,
            MembershipStatus.ACTIVE,
        )

    async def get_workspace_detail(self, context: WorkspaceContext) -> WorkspaceResponse:
        return _to_workspace_response(
            context.workspace,
            context.role,
            MembershipStatus(context.membership.status),
        )

    async def update_workspace(
        self,
        context: WorkspaceContext,
        payload: WorkspaceUpdateRequest,
    ) -> WorkspaceResponse:
        fields_set = payload.model_fields_set
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = WorkspaceRepository(context.session)
            workspace = await repo.get_by_id(context.workspace.id)
            if workspace is None:
                raise AppError(code="not_found", message="Workspace not found", status_code=404)

            if "name" in fields_set and payload.name is not None:
                workspace.name = payload.name
            if "default_currency" in fields_set and payload.default_currency is not None:
                workspace.default_currency = payload.default_currency
            workspace.updated_at = datetime.now(tz=UTC)
            await context.session.flush()

            return _to_workspace_response(
                workspace,
                context.role,
                MembershipStatus(context.membership.status),
            )

    async def list_members(self, context: WorkspaceContext) -> list[WorkspaceMemberResponse]:
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = WorkspaceRepository(context.session)
            rows = await repo.list_members_with_profiles(context.workspace.id)
            return [
                WorkspaceMemberResponse(
                    membership_id=membership.id,
                    workspace_id=membership.workspace_id,
                    user_id=membership.user_id,
                    role=parse_workspace_role(membership.role),
                    status=MembershipStatus(membership.status),
                    display_name=profile.display_name if isinstance(profile, Profile) else None,
                    avatar_url=profile.avatar_url if isinstance(profile, Profile) else None,
                    joined_at=membership.joined_at,
                    created_at=membership.created_at,
                )
                for membership, profile in rows
            ]

    async def update_member(
        self,
        context: WorkspaceContext,
        target_user_id: UUID,
        payload: MemberUpdateRequest,
    ) -> WorkspaceMemberResponse:
        if payload.role is None and payload.status is None:
            raise AppError(
                code="empty_update",
                message="Specify role or status to update",
                status_code=422,
            )

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = WorkspaceRepository(context.session)
            target_membership = await repo.get_membership(
                workspace_id=context.workspace.id,
                user_id=target_user_id,
            )
            if target_membership is None:
                raise AppError(
                    code="not_found",
                    message="Workspace member not found",
                    status_code=404,
                )

            target_current_role = parse_workspace_role(target_membership.role)

            if payload.role is not None:
                validate_member_role_change(
                    actor_user_id=context.principal.user_id,
                    actor_role=context.role,
                    target_user_id=target_user_id,
                    target_current_role=target_current_role,
                    target_new_role=payload.role,
                )
                target_membership.role = payload.role.value

            if payload.status is not None:
                validate_member_status_or_removal(
                    actor_user_id=context.principal.user_id,
                    actor_role=context.role,
                    target_user_id=target_user_id,
                    target_current_role=target_current_role,
                )
                target_membership.status = payload.status.value

            await context.session.flush()
            profile = await ProfileRepository(context.session).get_by_id(target_user_id)
            return WorkspaceMemberResponse(
                membership_id=target_membership.id,
                workspace_id=target_membership.workspace_id,
                user_id=target_membership.user_id,
                role=parse_workspace_role(target_membership.role),
                status=MembershipStatus(target_membership.status),
                display_name=profile.display_name if profile is not None else None,
                avatar_url=profile.avatar_url if profile is not None else None,
                joined_at=target_membership.joined_at,
                created_at=target_membership.created_at,
            )

    async def remove_member(
        self,
        context: WorkspaceContext,
        target_user_id: UUID,
    ) -> None:
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = WorkspaceRepository(context.session)
            target_membership = await repo.get_membership(
                workspace_id=context.workspace.id,
                user_id=target_user_id,
            )
            if target_membership is None:
                raise AppError(
                    code="not_found",
                    message="Workspace member not found",
                    status_code=404,
                )

            target_current_role = parse_workspace_role(target_membership.role)
            validate_member_status_or_removal(
                actor_user_id=context.principal.user_id,
                actor_role=context.role,
                target_user_id=target_user_id,
                target_current_role=target_current_role,
            )
            await repo.delete_membership(target_membership)


class InvitationService:
    """Invitation creation, Supabase Auth dispatch, revocation, and acceptance."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        dispatcher: InvitationDispatcher,
        email_verifier: EmailVerificationChecker | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._dispatcher = dispatcher
        self._email_verifier = email_verifier

    async def list_invitations(self, context: WorkspaceContext) -> list[InvitationResponse]:
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = InvitationRepository(context.session)
            invitations = await repo.list_for_workspace(context.workspace.id)
            return [_to_invitation_response(inv) for inv in invitations]

    async def create_invitation(
        self,
        context: WorkspaceContext,
        payload: InvitationCreateRequest,
    ) -> InvitationCreateResponse:
        validated_role = validate_invitation_role(payload.role.value)
        raw_token, token_hash = generate_invitation_token()
        now = datetime.now(tz=UTC)
        expires_at = now + timedelta(hours=self._settings.invitation_ttl_hours)

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = InvitationRepository(context.session)
            existing = await repo.get_pending_by_email(
                workspace_id=context.workspace.id,
                email=payload.email,
                for_update=True,
            )
            if existing is not None:
                if existing.expires_at > now:
                    raise AppError(
                        code="duplicate_pending_invitation",
                        message="An active pending invitation already exists for this email",
                        status_code=409,
                    )
                existing.status = InvitationStatus.EXPIRED.value
                existing.updated_at = now
                await context.session.flush()

            invitation = await repo.create(
                workspace_id=context.workspace.id,
                email=payload.email,
                role=validated_role.value,
                invited_by=context.principal.user_id,
                expires_at=expires_at,
                token_hash=token_hash,
            )

            redirect_to = f"{self._settings.cors_origins[0]}/invitations/accept?token={raw_token}"
            try:
                dispatch_result = await self._dispatcher.send_invitation(
                    email=payload.email,
                    redirect_to=redirect_to,
                    workspace_name=context.workspace.name,
                )
            except InvitationDeliveryError as exc:
                raise AppError(
                    code="invitation_delivery_failed",
                    message="Failed to dispatch invitation email",
                    status_code=502,
                ) from exc

            return InvitationCreateResponse(
                invitation=_to_invitation_response(invitation),
                email_sent=dispatch_result.email_sent,
                delivery_status=dispatch_result.delivery_status,
            )

    async def revoke_invitation(
        self,
        context: WorkspaceContext,
        invitation_id: UUID,
    ) -> InvitationResponse:
        now = datetime.now(tz=UTC)
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = InvitationRepository(context.session)
            invitation = await repo.get_by_id(
                workspace_id=context.workspace.id,
                invitation_id=invitation_id,
                for_update=True,
            )
            if invitation is None:
                raise AppError(
                    code="not_found",
                    message="Invitation not found",
                    status_code=404,
                )
            if invitation.status != InvitationStatus.PENDING.value:
                raise AppError(
                    code="invitation_not_pending",
                    message=f"Cannot revoke an invitation with status '{invitation.status}'",
                    status_code=409,
                )

            invitation.status = InvitationStatus.REVOKED.value
            invitation.revoked_at = now
            invitation.updated_at = now
            await context.session.flush()
            return _to_invitation_response(invitation)

    async def accept_invitation(
        self,
        principal: AuthenticatedPrincipal,
        raw_token: str,
    ) -> InvitationAcceptResponse:
        if not principal.email:
            raise AppError(
                code="email_not_verified",
                message="A verified email address is required to accept an invitation",
                status_code=403,
            )

        if self._email_verifier is None:
            raise AppError(
                code="email_verification_unavailable",
                message="Authoritative email verification service is unavailable",
                status_code=503,
            )

        try:
            auth_status = await self._email_verifier.verify_user_email(
                user_id=principal.user_id,
                expected_email=principal.email,
            )
        except EmailVerificationUnavailableError as exc:
            raise AppError(
                code="email_verification_unavailable",
                message="Authoritative email verification service is unavailable",
                status_code=503,
            ) from exc

        if auth_status.identity_mismatch or auth_status.email is None:
            raise AppError(
                code="email_verification_mismatch",
                message="Authenticated user email could not be matched against Auth records",
                status_code=403,
            )

        if not auth_status.email_verified:
            raise AppError(
                code="email_not_verified",
                message="A verified email address is required to accept an invitation",
                status_code=403,
            )

        verified_email = auth_status.email

        token_hash = hash_invitation_token(raw_token)
        now = datetime.now(tz=UTC)

        async with self._session.begin():
            await set_transaction_context(
                self._session,
                user_id=principal.user_id,
                workspace_id=None,
            )
            inv_repo = InvitationRepository(self._session)
            lookup = await inv_repo.lookup_for_acceptance(token_hash)
            if lookup is None:
                raise AppError(
                    code="invitation_not_found",
                    message="Invitation token is invalid or unavailable",
                    status_code=404,
                )

            await set_transaction_context(
                self._session,
                user_id=principal.user_id,
                workspace_id=lookup.workspace_id,
            )

            invitation = await inv_repo.get_by_id(
                workspace_id=lookup.workspace_id,
                invitation_id=lookup.id,
                for_update=True,
            )
            if invitation is None:
                raise AppError(
                    code="invitation_not_found",
                    message="Invitation token is invalid or unavailable",
                    status_code=404,
                )

            if invitation.status == InvitationStatus.ACCEPTED.value:
                raise AppError(
                    code="invitation_already_accepted",
                    message="This invitation has already been accepted",
                    status_code=409,
                )
            if invitation.status == InvitationStatus.REVOKED.value:
                raise AppError(
                    code="invitation_revoked",
                    message="This invitation has been revoked",
                    status_code=410,
                )
            if invitation.status == InvitationStatus.EXPIRED.value or invitation.expires_at <= now:
                raise AppError(
                    code="invitation_expired",
                    message="This invitation has expired",
                    status_code=410,
                )

            if not constant_time_equals(verified_email.lower(), invitation.email.lower()):
                raise AppError(
                    code="invitation_email_mismatch",
                    message="Authenticated email does not match the invitation email",
                    status_code=403,
                )

            validated_role = validate_invitation_role(invitation.role)
            ws_repo = WorkspaceRepository(self._session)
            existing_membership = await ws_repo.get_membership(
                workspace_id=invitation.workspace_id,
                user_id=principal.user_id,
            )
            if existing_membership is not None:
                raise AppError(
                    code="already_workspace_member",
                    message="You are already a member of this workspace",
                    status_code=409,
                )

            await ProfileRepository(self._session).ensure_profile(
                user_id=principal.user_id,
                display_name=_display_name_from_claims(principal),
            )
            await ws_repo.create_membership(
                workspace_id=invitation.workspace_id,
                user_id=principal.user_id,
                role=validated_role.value,
                status=MembershipStatus.ACTIVE.value,
            )

            invitation.status = InvitationStatus.ACCEPTED.value
            invitation.accepted_at = now
            invitation.accepted_by = principal.user_id
            invitation.updated_at = now
            await self._session.flush()

            return InvitationAcceptResponse(
                workspace_id=invitation.workspace_id,
                role=WorkspaceRole(validated_role.value),
                status=MembershipStatus.ACTIVE,
                invitation_id=invitation.id,
            )
