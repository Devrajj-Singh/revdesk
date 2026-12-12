"""Pydantic request and response schemas for Lead management (Issue #11)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from revdesk_api.core.leads import (
    LeadSource,
    LeadStatus,
    normalize_lead_email,
    normalize_lead_phone,
    resolve_lead_names,
)


def _strip_optional(value: object) -> object:
    if isinstance(value, str):
        trimmed = value.strip()
        return trimmed if trimmed else None
    return value


class LeadCreateRequest(BaseModel):
    """Payload to create a workspace-scoped CRM lead."""

    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    full_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=160)
    job_title: str | None = Field(default=None, max_length=120)
    source: LeadSource = LeadSource.MANUAL
    status: LeadStatus = LeadStatus.NEW
    notes: str | None = Field(default=None, max_length=4000)
    assigned_to: UUID | None = None

    @field_validator(
        "first_name",
        "last_name",
        "full_name",
        "email",
        "phone",
        "company_name",
        "job_title",
        "notes",
        mode="before",
    )
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        return _strip_optional(value)

    @field_validator("email")
    @classmethod
    def normalize_email_value(cls, value: EmailStr | None) -> str | None:
        return normalize_lead_email(str(value) if value is not None else None)

    @field_validator("phone")
    @classmethod
    def validate_phone_value(cls, value: str | None) -> str | None:
        display, _ = normalize_lead_phone(value)
        return display

    @field_validator("status")
    @classmethod
    def reject_converted_on_create(cls, value: LeadStatus) -> LeadStatus:
        if value == LeadStatus.CONVERTED:
            msg = "New leads cannot be created with status 'converted'"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_name_presence(self) -> "LeadCreateRequest":
        first, last, full = resolve_lead_names(
            first_name=self.first_name,
            last_name=self.last_name,
            full_name=self.full_name,
        )
        if len(full) > 200:
            msg = "Lead full_name must be 200 characters or fewer"
            raise ValueError(msg)
        self.first_name = first
        self.last_name = last
        self.full_name = full
        return self


class LeadUpdateRequest(BaseModel):
    """Partial update payload for a lead record."""

    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    full_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=160)
    job_title: str | None = Field(default=None, max_length=120)
    source: LeadSource | None = None
    status: LeadStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    assigned_to: UUID | None = None

    @field_validator(
        "first_name",
        "last_name",
        "full_name",
        "email",
        "phone",
        "company_name",
        "job_title",
        "notes",
        mode="before",
    )
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        return _strip_optional(value)

    @field_validator("email")
    @classmethod
    def normalize_email_value(cls, value: EmailStr | None) -> str | None:
        return normalize_lead_email(str(value) if value is not None else None)

    @field_validator("phone")
    @classmethod
    def validate_phone_value(cls, value: str | None) -> str | None:
        display, _ = normalize_lead_phone(value)
        return display


class LeadAssignRequest(BaseModel):
    """Request payload to assign or unassign a lead within the active workspace."""

    model_config = ConfigDict(extra="forbid")

    assigned_to: UUID | None


class LeadDuplicateCheckRequest(BaseModel):
    """Preflight payload to check potential workspace-scoped duplicate leads."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    exclude_lead_id: UUID | None = None

    @field_validator("email", "phone", mode="before")
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        return _strip_optional(value)

    @field_validator("email")
    @classmethod
    def normalize_email_value(cls, value: EmailStr | None) -> str | None:
        return normalize_lead_email(str(value) if value is not None else None)

    @field_validator("phone")
    @classmethod
    def validate_phone_value(cls, value: str | None) -> str | None:
        display, _ = normalize_lead_phone(value)
        return display


class LeadDuplicateCandidate(BaseModel):
    """Potential duplicate lead detected inside the same workspace."""

    id: UUID | None = None
    full_name: str
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    status: LeadStatus
    assigned_to: UUID | None = None
    matched_on: list[Literal["email", "phone"]]
    accessible: bool = True


class LeadResponse(BaseModel):
    """Lead representation returned by list, detail, create, update, and archive endpoints."""

    id: UUID
    workspace_id: UUID
    first_name: str | None = None
    last_name: str | None = None
    full_name: str
    email: str | None = None
    phone: str | None = None
    company_name: str | None = None
    job_title: str | None = None
    source: LeadSource
    status: LeadStatus
    notes: str | None = None
    assigned_to: UUID | None = None
    assigned_to_display_name: str | None = None
    created_by: UUID
    converted_contact_id: UUID | None = None
    converted_at: datetime | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LeadMutationResponse(BaseModel):
    """Create or update response including the lead and any duplicate candidates."""

    lead: LeadResponse
    duplicate_candidates: list[LeadDuplicateCandidate] = Field(default_factory=list)


class LeadDetailResponse(BaseModel):
    """Lead detail response including active workspace duplicate candidates."""

    lead: LeadResponse
    duplicate_candidates: list[LeadDuplicateCandidate] = Field(default_factory=list)


class LeadListResponse(BaseModel):
    """Paginated list of workspace leads."""

    items: list[LeadResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
