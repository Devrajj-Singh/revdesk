"""Pydantic schemas for profiles, workspaces, memberships, and invitations."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from revdesk_api.core.permissions import (
    InvitableRole,
    InvitationStatus,
    MembershipStatus,
    WorkspaceRole,
)

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def normalize_slug(raw: str) -> str:
    """Normalize a workspace slug to lowercase trimmed form."""
    return re.sub(r"-{2,}", "-", raw.strip().lower())


class ProfileResponse(BaseModel):
    """App-facing user profile linked to Supabase auth.users."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str | None = None
    avatar_url: str | None = None
    created_at: datetime
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    """Allow-listed profile update fields (never includes roles)."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)

    @field_validator("display_name", "avatar_url", mode="before")
    @classmethod
    def strip_blank_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed if trimmed else None
        return value


class WorkspaceMembershipSummary(BaseModel):
    """Summary of a user's membership in a workspace."""

    workspace_id: UUID
    workspace_name: str
    workspace_slug: str
    default_currency: str
    role: WorkspaceRole
    status: MembershipStatus
    joined_at: datetime


class MeResponse(BaseModel):
    """Current authenticated principal, profile, and active workspaces."""

    user_id: UUID
    email: str | None = None
    email_verified: bool
    email_verification_status: Literal["verified", "unverified", "unavailable"]
    profile: ProfileResponse
    workspaces: list[WorkspaceMembershipSummary]


class WorkspaceCreateRequest(BaseModel):
    """Request body to create a new workspace."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=3, max_length=50)
    default_currency: str = Field(default="USD", min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 2 or len(trimmed) > 120:
            msg = "Workspace name must be between 2 and 120 characters"
            raise ValueError(msg)
        return trimmed

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        normalized = normalize_slug(value)
        if not _SLUG_RE.match(normalized):
            msg = (
                "Workspace slug must be 3-50 lowercase alphanumeric characters or hyphens, "
                "starting and ending with an alphanumeric character"
            )
            raise ValueError(msg)
        return normalized

    @field_validator("default_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not _CURRENCY_RE.match(normalized):
            msg = "default_currency must be a 3-letter ISO currency code"
            raise ValueError(msg)
        return normalized


class WorkspaceUpdateRequest(BaseModel):
    """Allow-listed workspace settings update fields."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    default_currency: str | None = Field(default=None, min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if len(trimmed) < 2 or len(trimmed) > 120:
            msg = "Workspace name must be between 2 and 120 characters"
            raise ValueError(msg)
        return trimmed

    @field_validator("default_currency")
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not _CURRENCY_RE.match(normalized):
            msg = "default_currency must be a 3-letter ISO currency code"
            raise ValueError(msg)
        return normalized


class WorkspaceResponse(BaseModel):
    """Workspace detail response with caller membership context."""

    id: UUID
    name: str
    slug: str
    default_currency: str
    role: WorkspaceRole
    status: MembershipStatus
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class WorkspaceMemberResponse(BaseModel):
    """Workspace member detail with safe profile fields."""

    membership_id: UUID
    workspace_id: UUID
    user_id: UUID
    role: WorkspaceRole
    status: MembershipStatus
    display_name: str | None = None
    avatar_url: str | None = None
    joined_at: datetime
    created_at: datetime


class MemberUpdateRequest(BaseModel):
    """Request body for updating a workspace member's role or status."""

    model_config = ConfigDict(extra="forbid")

    role: WorkspaceRole | None = None
    status: MembershipStatus | None = None


class InvitationCreateRequest(BaseModel):
    """Request body for inviting a teammate to a workspace."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: InvitableRole = InvitableRole.SALES_REP

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class InvitationResponse(BaseModel):
    """Public invitation metadata (never includes token_hash)."""

    id: UUID
    workspace_id: UUID
    email: str
    role: InvitableRole
    invited_by: UUID
    status: InvitationStatus
    expires_at: datetime
    accepted_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class InvitationCreateResponse(BaseModel):
    """Response when creating an invitation, including honest email dispatch status."""

    invitation: InvitationResponse
    email_sent: bool
    delivery_status: Literal["sent", "existing_user_sign_in_required", "not_configured"]


class InvitationAcceptRequest(BaseModel):
    """Request body for accepting an invitation with its secret token."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)

    @field_validator("token")
    @classmethod
    def validate_token(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 16:
            msg = "Invitation token is invalid"
            raise ValueError(msg)
        return trimmed


class InvitationAcceptResponse(BaseModel):
    """Outcome of accepting a workspace invitation."""

    workspace_id: UUID
    role: WorkspaceRole
    status: MembershipStatus
    invitation_id: UUID


class PendingInvitationResponse(BaseModel):
    """Pending invitation visible only to the authoritatively email-verified recipient."""

    id: UUID
    workspace_id: UUID
    workspace_name: str
    workspace_slug: str
    email: str
    role: InvitableRole
    expires_at: datetime
    created_at: datetime
