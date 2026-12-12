"""Persistence repositories for profiles, workspaces, memberships, and invitations."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.models.invitation import WorkspaceInvitation
from revdesk_api.models.membership import WorkspaceMembership
from revdesk_api.models.profile import Profile
from revdesk_api.models.workspace import Workspace


@dataclass(frozen=True, slots=True)
class InvitationLookupRecord:
    """Minimal invitation lookup returned by private.lookup_invitation_for_acceptance."""

    id: UUID
    workspace_id: UUID
    email: str
    role: str
    status: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class PendingInvitationRecord:
    """Pending invitation summary scoped to a verified recipient email."""

    id: UUID
    workspace_id: UUID
    workspace_name: str
    workspace_slug: str
    email: str
    role: str
    expires_at: datetime
    created_at: datetime


class ProfileRepository:
    """Data access for public.profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> Profile | None:
        result = await self._session.execute(select(Profile).where(Profile.id == user_id))
        return result.scalar_one_or_none()

    async def ensure_profile(
        self,
        *,
        user_id: UUID,
        display_name: str | None = None,
        avatar_url: str | None = None,
    ) -> Profile:
        existing = await self.get_by_id(user_id)
        if existing is not None:
            return existing

        profile = Profile(
            id=user_id,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        self._session.add(profile)
        await self._session.flush()
        return profile

    async def update_profile(
        self,
        profile: Profile,
        *,
        display_name: str | None,
        avatar_url: str | None,
        update_display_name: bool,
        update_avatar_url: bool,
    ) -> Profile:
        if update_display_name:
            profile.display_name = display_name
        if update_avatar_url:
            profile.avatar_url = avatar_url
        profile.updated_at = datetime.now(tz=UTC)
        await self._session.flush()
        return profile


class WorkspaceRepository:
    """Data access for public.workspaces and public.workspace_memberships."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_workspace(
        self,
        *,
        workspace_id: UUID,
        name: str,
        slug: str,
        default_currency: str,
        created_by: UUID,
    ) -> Workspace:
        workspace = Workspace(
            id=workspace_id,
            name=name,
            slug=slug,
            default_currency=default_currency,
            created_by=created_by,
        )
        self._session.add(workspace)
        await self._session.flush()
        return workspace

    async def get_by_id(self, workspace_id: UUID) -> Workspace | None:
        result = await self._session.execute(select(Workspace).where(Workspace.id == workspace_id))
        return result.scalar_one_or_none()

    async def list_active_for_user(
        self,
        user_id: UUID,
    ) -> list[tuple[Workspace, WorkspaceMembership]]:
        stmt = (
            select(Workspace, WorkspaceMembership)
            .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
            .where(
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.status == "active",
            )
            .order_by(Workspace.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def get_membership(
        self,
        *,
        workspace_id: UUID,
        user_id: UUID,
    ) -> WorkspaceMembership | None:
        stmt = select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_membership(
        self,
        *,
        workspace_id: UUID,
        user_id: UUID,
        role: str,
        status: str = "active",
    ) -> WorkspaceMembership:
        membership = WorkspaceMembership(
            workspace_id=workspace_id,
            user_id=user_id,
            role=role,
            status=status,
        )
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def list_members_with_profiles(
        self,
        workspace_id: UUID,
    ) -> list[tuple[WorkspaceMembership, Profile | None]]:
        stmt = (
            select(WorkspaceMembership, Profile)
            .outerjoin(Profile, Profile.id == WorkspaceMembership.user_id)
            .where(WorkspaceMembership.workspace_id == workspace_id)
            .order_by(WorkspaceMembership.joined_at.asc())
        )
        result = await self._session.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def delete_membership(self, membership: WorkspaceMembership) -> None:
        await self._session.delete(membership)
        await self._session.flush()


class InvitationRepository:
    """Data access for public.workspace_invitations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_workspace(self, workspace_id: UUID) -> list[WorkspaceInvitation]:
        stmt = (
            select(WorkspaceInvitation)
            .where(WorkspaceInvitation.workspace_id == workspace_id)
            .order_by(WorkspaceInvitation.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(
        self,
        *,
        workspace_id: UUID,
        invitation_id: UUID,
        for_update: bool = False,
    ) -> WorkspaceInvitation | None:
        stmt = select(WorkspaceInvitation).where(
            WorkspaceInvitation.workspace_id == workspace_id,
            WorkspaceInvitation.id == invitation_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_pending_by_email(
        self,
        *,
        workspace_id: UUID,
        email: str,
        for_update: bool = False,
    ) -> WorkspaceInvitation | None:
        stmt = select(WorkspaceInvitation).where(
            WorkspaceInvitation.workspace_id == workspace_id,
            WorkspaceInvitation.status == "pending",
            WorkspaceInvitation.email == email.lower(),
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        workspace_id: UUID,
        email: str,
        role: str,
        invited_by: UUID,
        expires_at: datetime,
        token_hash: str,
    ) -> WorkspaceInvitation:
        invitation = WorkspaceInvitation(
            workspace_id=workspace_id,
            email=email.lower(),
            role=role,
            invited_by=invited_by,
            status="pending",
            expires_at=expires_at,
            token_hash=token_hash,
        )
        self._session.add(invitation)
        await self._session.flush()
        return invitation

    async def lookup_for_acceptance(self, token_hash: str) -> InvitationLookupRecord | None:
        """Resolve an invitation's workspace via the restricted SECURITY DEFINER helper."""
        stmt = text(
            "SELECT id, workspace_id, email, role, status, expires_at "
            "FROM private.lookup_invitation_for_acceptance(:token_hash)"
        )
        result = await self._session.execute(stmt, {"token_hash": token_hash})
        row = result.mappings().first()
        if row is None:
            return None
        return InvitationLookupRecord(
            id=row["id"],
            workspace_id=row["workspace_id"],
            email=row["email"],
            role=row["role"],
            status=row["status"],
            expires_at=row["expires_at"],
        )

    async def lookup_for_acceptance_by_id(
        self,
        *,
        invitation_id: UUID,
        verified_email: str,
    ) -> InvitationLookupRecord | None:
        """Resolve an invitation by ID only when its normalized email matches the verified user."""
        stmt = text(
            "SELECT id, workspace_id, email, role, status, expires_at "
            "FROM private.lookup_invitation_for_acceptance_by_id(:invitation_id, :email)"
        )
        result = await self._session.execute(
            stmt,
            {"invitation_id": invitation_id, "email": verified_email.strip().lower()},
        )
        row = result.mappings().first()
        if row is None:
            return None
        return InvitationLookupRecord(
            id=row["id"],
            workspace_id=row["workspace_id"],
            email=row["email"],
            role=row["role"],
            status=row["status"],
            expires_at=row["expires_at"],
        )

    async def list_pending_for_verified_email(
        self,
        verified_email: str,
    ) -> list[PendingInvitationRecord]:
        """List non-expired pending invitations matching an authoritatively verified email."""
        stmt = text(
            "SELECT id, workspace_id, workspace_name, workspace_slug, email, role, "
            "expires_at, created_at "
            "FROM private.list_pending_invitations_for_verified_email(:email)"
        )
        result = await self._session.execute(stmt, {"email": verified_email.strip().lower()})
        return [
            PendingInvitationRecord(
                id=row["id"],
                workspace_id=row["workspace_id"],
                workspace_name=row["workspace_name"],
                workspace_slug=row["workspace_slug"],
                email=row["email"],
                role=row["role"],
                expires_at=row["expires_at"],
                created_at=row["created_at"],
            )
            for row in result.mappings().all()
        ]
