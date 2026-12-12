"""Unit tests for lead normalization, transitions, schema validation, and duplicate masking."""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from revdesk_api.core.exceptions import AppError
from revdesk_api.core.leads import (
    LeadSource,
    LeadStatus,
    normalize_lead_email,
    normalize_lead_phone,
    resolve_lead_names,
    validate_lead_status_transition,
)
from revdesk_api.core.permissions import MembershipStatus, WorkspaceRole
from revdesk_api.dependencies.workspace import WorkspaceContext
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.leads import (
    LeadCreateRequest,
    LeadDuplicateCheckRequest,
    LeadUpdateRequest,
)
from revdesk_api.services.leads import _to_duplicate_candidate


def _make_context(role: WorkspaceRole, user_id: Any | None = None) -> WorkspaceContext:
    uid = user_id or uuid4()
    return WorkspaceContext(
        principal=AuthenticatedPrincipal(
            user_id=uid,
            email="rep@example.com",
            email_verified=True,
            display_name="Rep User",
        ),
        workspace=SimpleNamespace(id=uuid4(), slug="acme", name="Acme"),  # type: ignore[arg-type]
        membership=SimpleNamespace(status=MembershipStatus.ACTIVE.value),  # type: ignore[arg-type]
        role=role,
        session=None,  # type: ignore[arg-type]
    )


def test_lead_email_and_phone_normalization() -> None:
    assert normalize_lead_email(None) is None
    assert normalize_lead_email("   ") is None
    assert normalize_lead_email("  Alice.Jones@Acme.COM ") == "alice.jones@acme.com"

    assert normalize_lead_phone(None) == (None, None)
    assert normalize_lead_phone("   ") == (None, None)
    display, digits = normalize_lead_phone("  +1 (415) 555-0199  ")
    assert display == "+1 (415) 555-0199"
    assert digits == "14155550199"

    with pytest.raises(ValueError, match="7 and 15 digits"):
        normalize_lead_phone("12345")

    with pytest.raises(ValueError, match="7 and 15 digits"):
        normalize_lead_phone("1234567890123456")


def test_resolve_lead_names_synchronizes_parts() -> None:
    assert resolve_lead_names(
        first_name="  Ada ",
        last_name=" Lovelace ",
        full_name=None,
    ) == ("Ada", "Lovelace", "Ada Lovelace")

    assert resolve_lead_names(
        first_name=None,
        last_name=None,
        full_name="  Grace Hopper  ",
    ) == ("Grace", "Hopper", "Grace Hopper")

    assert resolve_lead_names(
        first_name=None,
        last_name=None,
        full_name="Cher",
    ) == ("Cher", None, "Cher")

    with pytest.raises(ValueError, match="first_name or full_name"):
        resolve_lead_names(first_name="  ", last_name="", full_name=None)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (LeadStatus.NEW, LeadStatus.NEW),
        (LeadStatus.NEW, LeadStatus.WORKING),
        (LeadStatus.NEW, LeadStatus.QUALIFIED),
        (LeadStatus.NEW, LeadStatus.UNQUALIFIED),
        (LeadStatus.WORKING, LeadStatus.QUALIFIED),
        (LeadStatus.WORKING, LeadStatus.UNQUALIFIED),
        (LeadStatus.QUALIFIED, LeadStatus.WORKING),
        (LeadStatus.QUALIFIED, LeadStatus.UNQUALIFIED),
        (LeadStatus.UNQUALIFIED, LeadStatus.WORKING),
    ],
)
def test_allowed_status_transitions_succeed(current: LeadStatus, target: LeadStatus) -> None:
    validate_lead_status_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target", "expected_code"),
    [
        (LeadStatus.NEW, LeadStatus.CONVERTED, "invalid_status_transition"),
        (LeadStatus.WORKING, LeadStatus.NEW, "invalid_status_transition"),
        (LeadStatus.QUALIFIED, LeadStatus.NEW, "invalid_status_transition"),
        (LeadStatus.QUALIFIED, LeadStatus.CONVERTED, "invalid_status_transition"),
        (LeadStatus.UNQUALIFIED, LeadStatus.QUALIFIED, "invalid_status_transition"),
        (LeadStatus.UNQUALIFIED, LeadStatus.NEW, "invalid_status_transition"),
        (LeadStatus.CONVERTED, LeadStatus.WORKING, "lead_already_converted"),
        (LeadStatus.CONVERTED, LeadStatus.CONVERTED, "lead_already_converted"),
    ],
)
def test_disallowed_status_transitions_raise_422(
    current: LeadStatus,
    target: LeadStatus,
    expected_code: str,
) -> None:
    with pytest.raises(AppError) as exc_info:
        validate_lead_status_transition(current, target)
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == expected_code


def test_lead_schemas_enforce_strict_validation() -> None:
    valid = LeadCreateRequest(
        first_name=" Sam ",
        last_name=" Altman ",
        email=" Sam@Example.COM ",
        phone="+1 415-555-0101",
        source=LeadSource.INBOUND,
    )
    assert valid.full_name == "Sam Altman"
    assert valid.email == "sam@example.com"
    assert valid.status == LeadStatus.NEW

    with pytest.raises(ValidationError):
        LeadCreateRequest(first_name="Sam", extra_field="nope")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        LeadCreateRequest(first_name="Sam", status=LeadStatus.CONVERTED)

    with pytest.raises(ValidationError):
        LeadCreateRequest(first_name="Sam", email="not-an-email")

    with pytest.raises(ValidationError):
        LeadCreateRequest(first_name="Sam", phone="999")

    with pytest.raises(ValidationError):
        LeadCreateRequest(email="missing-name@example.com")

    update = LeadUpdateRequest(email="  ", phone=" ")
    assert update.email is None
    assert update.phone is None

    dup_req = LeadDuplicateCheckRequest(email="  UPPER@Acme.IO ", phone="415-555-0101")
    assert dup_req.email == "upper@acme.io"
    assert dup_req.phone == "415-555-0101"


def test_duplicate_candidate_masks_teammate_lead_for_sales_rep() -> None:
    rep_id = uuid4()
    other_rep_id = uuid4()
    lead_id = uuid4()
    candidate = SimpleNamespace(
        id=lead_id,
        full_name="Private Prospect",
        company_name="Secret Corp",
        email="dup@acme.com",
        phone="+1 415 555 0100",
        phone_normalized="14155550100",
        status=LeadStatus.WORKING.value,
        assigned_to=other_rep_id,
        created_by=other_rep_id,
        created_at=datetime.now(tz=UTC),
    )

    rep_context = _make_context(WorkspaceRole.SALES_REP, user_id=rep_id)
    masked = _to_duplicate_candidate(
        candidate,  # type: ignore[arg-type]
        target_email="dup@acme.com",
        target_phone_norm="14155550100",
        context=rep_context,
    )
    assert masked.accessible is False
    assert masked.id is None
    assert masked.email is None
    assert masked.phone is None
    assert masked.company_name is None
    assert masked.assigned_to is None
    assert masked.full_name == "Existing workspace lead (owned by teammate)"
    assert masked.matched_on == ["email", "phone"]

    manager_context = _make_context(WorkspaceRole.MANAGER, user_id=rep_id)
    unmasked = _to_duplicate_candidate(
        candidate,  # type: ignore[arg-type]
        target_email="dup@acme.com",
        target_phone_norm=None,
        context=manager_context,
    )
    assert unmasked.accessible is True
    assert unmasked.id == lead_id
    assert unmasked.email == "dup@acme.com"
    assert unmasked.company_name == "Secret Corp"
    assert unmasked.matched_on == ["email"]
