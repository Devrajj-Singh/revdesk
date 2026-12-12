"""Lead domain enums, normalization helpers, and validated status transitions."""

import re
from enum import StrEnum

from revdesk_api.core.exceptions import AppError


class LeadStatus(StrEnum):
    """Allowed lead lifecycle statuses matching public.leads check constraint."""

    NEW = "new"
    WORKING = "working"
    QUALIFIED = "qualified"
    UNQUALIFIED = "unqualified"
    CONVERTED = "converted"


class LeadSource(StrEnum):
    """Allow-listed lead acquisition sources."""

    MANUAL = "manual"
    WEBSITE = "website"
    INBOUND = "inbound"
    REFERRAL = "referral"
    OUTBOUND = "outbound"
    EVENT = "event"
    PARTNER = "partner"
    API = "api"
    CSV_IMPORT = "csv_import"
    OTHER = "other"


class LeadSortField(StrEnum):
    """Allow-listed sort columns for GET /leads."""

    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    FULL_NAME = "full_name"
    COMPANY_NAME = "company_name"
    STATUS = "status"
    SOURCE = "source"


class SortDirection(StrEnum):
    """Allowed sort directions."""

    ASC = "asc"
    DESC = "desc"


# Status transition rules for Issue #11 CRUD/lifecycle:
# - 'converted' cannot be entered or exited via standard lead updates; it belongs to #14 conversion.
# - 'working' and 'qualified' cannot revert to 'new'.
# - 'unqualified' must reopen to 'working' before moving back to 'qualified'.
ALLOWED_LEAD_STATUS_TRANSITIONS: dict[LeadStatus, frozenset[LeadStatus]] = {
    LeadStatus.NEW: frozenset(
        {LeadStatus.NEW, LeadStatus.WORKING, LeadStatus.QUALIFIED, LeadStatus.UNQUALIFIED}
    ),
    LeadStatus.WORKING: frozenset(
        {LeadStatus.WORKING, LeadStatus.QUALIFIED, LeadStatus.UNQUALIFIED}
    ),
    LeadStatus.QUALIFIED: frozenset(
        {LeadStatus.QUALIFIED, LeadStatus.WORKING, LeadStatus.UNQUALIFIED}
    ),
    LeadStatus.UNQUALIFIED: frozenset({LeadStatus.UNQUALIFIED, LeadStatus.WORKING}),
    LeadStatus.CONVERTED: frozenset(),
}

_DIGITS_RE = re.compile(r"\D+")


def normalize_lead_email(raw_email: str | None) -> str | None:
    """Normalize an optional lead email address to lowercase trimmed form."""
    if raw_email is None:
        return None
    trimmed = raw_email.strip().lower()
    return trimmed if trimmed else None


def normalize_lead_phone(raw_phone: str | None) -> tuple[str | None, str | None]:
    """Return (display_phone, digits_only_phone) validating 7-15 digits when non-empty."""
    if raw_phone is None:
        return None, None
    display = raw_phone.strip()
    if not display:
        return None, None
    digits = _DIGITS_RE.sub("", display)
    if len(digits) < 7 or len(digits) > 15:
        msg = "Phone number must contain between 7 and 15 digits"
        raise ValueError(msg)
    return display[:40], digits


def resolve_lead_names(
    *,
    first_name: str | None,
    last_name: str | None,
    full_name: str | None,
) -> tuple[str | None, str | None, str]:
    """Synchronize (first_name, last_name, full_name) consistently from user input."""
    clean_first = first_name.strip() if first_name and first_name.strip() else None
    clean_last = last_name.strip() if last_name and last_name.strip() else None
    clean_full = full_name.strip() if full_name and full_name.strip() else None

    if clean_first is not None or clean_last is not None:
        computed_full = clean_full or " ".join(
            part for part in (clean_first, clean_last) if part is not None
        )
        return clean_first, clean_last, computed_full

    if clean_full is not None:
        parts = clean_full.split(None, 1)
        derived_first = parts[0]
        derived_last = parts[1] if len(parts) > 1 else None
        return derived_first, derived_last, clean_full

    msg = "Either first_name or full_name is required"
    raise ValueError(msg)


def validate_lead_status_transition(current: LeadStatus, target: LeadStatus) -> None:
    """Enforce validated lead status transitions, failing with 422 on invalid moves."""
    if current == LeadStatus.CONVERTED:
        raise AppError(
            code="lead_already_converted",
            message="Converted leads cannot change status",
            status_code=422,
        )
    if target == LeadStatus.CONVERTED:
        raise AppError(
            code="invalid_status_transition",
            message="Leads can only be marked converted via the lead conversion workflow",
            status_code=422,
        )
    if target not in ALLOWED_LEAD_STATUS_TRANSITIONS[current]:
        raise AppError(
            code="invalid_status_transition",
            message=f"Cannot transition lead status from '{current.value}' to '{target.value}'",
            status_code=422,
        )
