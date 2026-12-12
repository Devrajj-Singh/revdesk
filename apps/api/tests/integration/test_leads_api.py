"""API integration tests for Lead endpoint validation, auth, RBAC, and lifecycle errors."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from revdesk_api.core.config import Settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.leads import LeadSource, LeadStatus
from revdesk_api.core.permissions import MembershipStatus, WorkspaceRole
from revdesk_api.dependencies.workspace import WorkspaceContext, get_workspace_context
from revdesk_api.main import create_app
from revdesk_api.models.lead import Lead
from revdesk_api.repositories.leads import LeadRowWithAssignee
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.schemas.leads import (
    LeadAssignRequest,
    LeadCreateRequest,
    LeadUpdateRequest,
)
from revdesk_api.services import leads as lead_service_module
from revdesk_api.services.leads import LeadService


class _NoOpTransaction:
    @asynccontextmanager
    async def begin(self) -> Any:
        yield


class _FakeSession(_NoOpTransaction):
    async def flush(self) -> None:
        return None


def _build_test_context(
    *,
    role: WorkspaceRole,
    user_id: UUID | None = None,
    workspace_id: UUID | None = None,
) -> WorkspaceContext:
    uid = user_id or uuid4()
    ws_id = workspace_id or uuid4()
    return WorkspaceContext(
        principal=AuthenticatedPrincipal(
            user_id=uid,
            email="actor@example.com",
            email_verified=True,
            display_name="Actor",
        ),
        workspace=SimpleNamespace(id=ws_id, slug="acme", name="Acme"),  # type: ignore[arg-type]
        membership=SimpleNamespace(status=MembershipStatus.ACTIVE.value),  # type: ignore[arg-type]
        role=role,
        session=_FakeSession(),  # type: ignore[arg-type]
    )


def _sample_lead(
    *,
    workspace_id: UUID,
    created_by: UUID,
    assigned_to: UUID | None = None,
    status: LeadStatus = LeadStatus.NEW,
    archived_at: datetime | None = None,
    email: str | None = "lead@acme.com",
    phone: str | None = "+1 415-555-0100",
    phone_normalized: str | None = "14155550100",
) -> Lead:
    now = datetime.now(tz=UTC)
    return Lead(
        id=uuid4(),
        workspace_id=workspace_id,
        first_name="Jordan",
        last_name="Lee",
        full_name="Jordan Lee",
        email=email,
        phone=phone,
        phone_normalized=phone_normalized,
        company_name="Acme Corp",
        job_title="VP Sales",
        source=LeadSource.MANUAL.value,
        status=status.value,
        notes="Initial discovery call",
        assigned_to=assigned_to,
        created_by=created_by,
        converted_contact_id=None,
        converted_at=None,
        archived_at=archived_at,
        created_at=now,
        updated_at=now,
    )


def _make_unauthenticated_client() -> TestClient:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret="test-leads-hs256-jwt-secret-32b",
    )
    return TestClient(create_app(settings))


def test_lead_endpoints_require_authentication() -> None:
    client = _make_unauthenticated_client()
    ws_id = uuid4()
    lead_id = uuid4()

    requests: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", f"/api/v1/workspaces/{ws_id}/leads", None),
        ("POST", f"/api/v1/workspaces/{ws_id}/leads", {"full_name": "Test Lead"}),
        ("POST", f"/api/v1/workspaces/{ws_id}/leads/duplicate-check", {"email": "a@b.com"}),
        ("GET", f"/api/v1/workspaces/{ws_id}/leads/{lead_id}", None),
        ("PATCH", f"/api/v1/workspaces/{ws_id}/leads/{lead_id}", {"status": "working"}),
        ("POST", f"/api/v1/workspaces/{ws_id}/leads/{lead_id}/assign", {"assigned_to": None}),
        ("POST", f"/api/v1/workspaces/{ws_id}/leads/{lead_id}/archive", None),
        ("DELETE", f"/api/v1/workspaces/{ws_id}/leads/{lead_id}", None),
    ]
    for method, path, body in requests:
        response = client.request(method, path, json=body)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthenticated"


def test_list_leads_query_validation_rejects_invalid_params() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret="test-leads-hs256-jwt-secret-32b",
    )
    app = create_app(settings)
    ctx = _build_test_context(role=WorkspaceRole.OWNER)
    app.dependency_overrides[get_workspace_context] = lambda: ctx
    client = TestClient(app)

    ws_id = ctx.workspace.id

    bad_sort = client.get(f"/api/v1/workspaces/{ws_id}/leads?sort_by=email")
    assert bad_sort.status_code == 422

    bad_dir = client.get(f"/api/v1/workspaces/{ws_id}/leads?sort_dir=sideways")
    assert bad_dir.status_code == 422

    bad_page = client.get(f"/api/v1/workspaces/{ws_id}/leads?page=0")
    assert bad_page.status_code == 422

    bad_page_size = client.get(f"/api/v1/workspaces/{ws_id}/leads?page_size=250")
    assert bad_page_size.status_code == 422

    bad_date_range = client.get(
        f"/api/v1/workspaces/{ws_id}/leads"
        "?created_from=2026-12-10T00:00:00Z&created_to=2026-12-01T00:00:00Z"
    )
    assert bad_date_range.status_code == 422
    assert bad_date_range.json()["error"]["code"] == "invalid_date_range"


def test_sales_rep_cannot_hit_assign_route_or_cross_rep_mutations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret="test-leads-hs256-jwt-secret-32b",
    )
    app = create_app(settings)
    rep_ctx = _build_test_context(role=WorkspaceRole.SALES_REP)
    app.dependency_overrides[get_workspace_context] = lambda: rep_ctx
    client = TestClient(app)

    ws_id = rep_ctx.workspace.id
    lead_id = uuid4()

    assign_resp = client.post(
        f"/api/v1/workspaces/{ws_id}/leads/{lead_id}/assign",
        json={"assigned_to": str(rep_ctx.principal.user_id)},
    )
    assert assign_resp.status_code == 403
    assert assign_resp.json()["error"]["code"] == "forbidden"

    async def noop_set_ctx(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(lead_service_module, "set_transaction_context", noop_set_ctx)

    other_user = uuid4()
    other_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=other_user,
        assigned_to=other_user,
    )

    class _StubRepo:
        def __init__(self, _session: Any) -> None:
            pass

        async def get_by_id(self, **kwargs: Any) -> Lead | None:
            return other_lead

        async def get_assignee_display_name(self, _uid: UUID | None) -> str | None:
            return "Other Rep"

        async def find_duplicate_candidates(self, **kwargs: Any) -> list[Lead]:
            return []

    monkeypatch.setattr(lead_service_module, "LeadRepository", _StubRepo)

    get_other = client.get(f"/api/v1/workspaces/{ws_id}/leads/{other_lead.id}")
    assert get_other.status_code == 403

    patch_other = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{other_lead.id}",
        json={"notes": "Trying to edit teammate lead"},
    )
    assert patch_other.status_code == 403

    archive_other = client.post(f"/api/v1/workspaces/{ws_id}/leads/{other_lead.id}/archive")
    assert archive_other.status_code == 403


async def test_lead_service_lifecycle_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    async def noop_set_ctx(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(lead_service_module, "set_transaction_context", noop_set_ctx)

    ws_id = uuid4()
    owner_id = uuid4()
    rep_id = uuid4()
    archived_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=owner_id,
        assigned_to=owner_id,
        status=LeadStatus.WORKING,
        archived_at=datetime.now(tz=UTC),
    )
    active_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=owner_id,
        assigned_to=owner_id,
        status=LeadStatus.WORKING,
    )
    leads_by_id = {archived_lead.id: archived_lead, active_lead.id: active_lead}
    active_members = {owner_id}

    class _FakeRepo:
        def __init__(self, _session: Any) -> None:
            pass

        async def is_active_workspace_member(self, *, workspace_id: UUID, user_id: UUID) -> bool:
            return workspace_id == ws_id and user_id in active_members

        async def get_by_id(
            self, *, workspace_id: UUID, lead_id: UUID, **kwargs: Any
        ) -> Lead | None:
            if workspace_id != ws_id:
                return None
            return leads_by_id.get(lead_id)

        async def get_assignee_display_name(self, user_id: UUID | None) -> str | None:
            return "Owner" if user_id == owner_id else None

        async def find_duplicate_candidates(self, **kwargs: Any) -> list[Lead]:
            return [active_lead]

        async def list_leads(self, **kwargs: Any) -> tuple[list[LeadRowWithAssignee], int]:
            return [LeadRowWithAssignee(lead=active_lead, assignee_display_name="Owner")], 1

    monkeypatch.setattr(lead_service_module, "LeadRepository", _FakeRepo)

    owner_ctx = _build_test_context(
        role=WorkspaceRole.OWNER,
        user_id=owner_id,
        workspace_id=ws_id,
    )
    rep_ctx = _build_test_context(
        role=WorkspaceRole.SALES_REP,
        user_id=rep_id,
        workspace_id=ws_id,
    )

    service = LeadService(owner_ctx.session)

    # Sales rep cannot assign a new lead to someone else.
    with pytest.raises(AppError) as rep_assign_err:
        await service.create_lead(
            rep_ctx,
            LeadCreateRequest(full_name="Self Prospect", assigned_to=owner_id),
        )
    assert rep_assign_err.value.status_code == 403

    # Owner cannot assign to a non-member or suspended user.
    with pytest.raises(AppError) as non_member_err:
        await service.assign_lead(
            owner_ctx,
            active_lead.id,
            LeadAssignRequest(assigned_to=uuid4()),
        )
    assert non_member_err.value.status_code == 422
    assert non_member_err.value.code == "invalid_assignee"

    # Archived leads reject update, assign, and repeated archive with 409.
    with pytest.raises(AppError) as upd_archived_err:
        await service.update_lead(
            owner_ctx,
            archived_lead.id,
            LeadUpdateRequest(notes="Post-archive edit"),
        )
    assert upd_archived_err.value.status_code == 409
    assert upd_archived_err.value.code == "lead_archived"

    with pytest.raises(AppError) as assign_archived_err:
        await service.assign_lead(
            owner_ctx,
            archived_lead.id,
            LeadAssignRequest(assigned_to=None),
        )
    assert assign_archived_err.value.status_code == 409

    with pytest.raises(AppError) as re_archive_err:
        await service.archive_lead(owner_ctx, archived_lead.id)
    assert re_archive_err.value.status_code == 409

    # Missing lead returns 404.
    with pytest.raises(AppError) as missing_err:
        await service.get_lead(owner_ctx, uuid4())
    assert missing_err.value.status_code == 404

    # Invalid transition on active lead returns 422.
    with pytest.raises(AppError) as bad_transition_err:
        await service.update_lead(
            owner_ctx,
            active_lead.id,
            LeadUpdateRequest(status=LeadStatus.NEW),
        )
    assert bad_transition_err.value.status_code == 422
    assert bad_transition_err.value.code == "invalid_status_transition"

    # Scoped list passes sales_rep user ID while owner receives unfiltered workspace scope.
    listed = await service.list_leads(rep_ctx)
    assert listed.total == 1
    assert listed.total_pages == 1


def test_http_lead_status_validation_and_transition_rejections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTTP POST and PATCH enforce LeadStatus schema rules and disallowed transition checks."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret="test-leads-hs256-jwt-secret-32b",
    )
    app = create_app(settings)
    owner_ctx = _build_test_context(role=WorkspaceRole.OWNER)
    app.dependency_overrides[get_workspace_context] = lambda: owner_ctx
    client = TestClient(app)

    ws_id = owner_ctx.workspace.id
    owner_id = owner_ctx.principal.user_id

    async def noop_set_ctx(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(lead_service_module, "set_transaction_context", noop_set_ctx)

    working_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=owner_id,
        assigned_to=owner_id,
        status=LeadStatus.WORKING,
    )
    unqualified_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=owner_id,
        assigned_to=owner_id,
        status=LeadStatus.UNQUALIFIED,
    )
    converted_lead = _sample_lead(
        workspace_id=ws_id,
        created_by=owner_id,
        assigned_to=owner_id,
        status=LeadStatus.CONVERTED,
    )
    converted_lead.converted_at = datetime.now(tz=UTC)
    leads_by_id = {
        working_lead.id: working_lead,
        unqualified_lead.id: unqualified_lead,
        converted_lead.id: converted_lead,
    }

    class _StubRepo:
        def __init__(self, _session: Any) -> None:
            pass

        async def get_by_id(
            self, *, workspace_id: UUID, lead_id: UUID, **kwargs: Any
        ) -> Lead | None:
            if workspace_id != ws_id:
                return None
            return leads_by_id.get(lead_id)

        async def get_assignee_display_name(self, _uid: UUID | None) -> str | None:
            return "Actor"

        async def find_duplicate_candidates(self, **kwargs: Any) -> list[Lead]:
            return []

    monkeypatch.setattr(lead_service_module, "LeadRepository", _StubRepo)

    # HTTP POST with unsupported status or 'converted'.
    post_unsupported = client.post(
        f"/api/v1/workspaces/{ws_id}/leads",
        json={"full_name": "Status Test", "status": "closed_won"},
    )
    assert post_unsupported.status_code == 422
    assert post_unsupported.json()["error"]["code"] == "validation_error"

    post_converted = client.post(
        f"/api/v1/workspaces/{ws_id}/leads",
        json={"full_name": "Converted Create", "status": "converted"},
    )
    assert post_converted.status_code == 422
    assert post_converted.json()["error"]["code"] == "validation_error"

    # HTTP PATCH with unsupported status or explicit null.
    patch_unsupported = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{working_lead.id}",
        json={"status": "closed_won"},
    )
    assert patch_unsupported.status_code == 422
    assert patch_unsupported.json()["error"]["code"] == "validation_error"

    patch_null = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{working_lead.id}",
        json={"status": None},
    )
    assert patch_null.status_code == 422
    assert patch_null.json()["error"]["code"] == "validation_error"

    # HTTP PATCH attempting transition to 'converted'.
    patch_to_converted = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{working_lead.id}",
        json={"status": "converted"},
    )
    assert patch_to_converted.status_code == 422
    assert patch_to_converted.json()["error"]["code"] == "invalid_status_transition"

    # HTTP PATCH attempting unqualified -> qualified (must reopen to working first).
    patch_unqualified_to_qualified = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{unqualified_lead.id}",
        json={"status": "qualified"},
    )
    assert patch_unqualified_to_qualified.status_code == 422
    assert patch_unqualified_to_qualified.json()["error"]["code"] == "invalid_status_transition"

    # HTTP PATCH attempting to change an already-converted lead.
    patch_already_converted = client.patch(
        f"/api/v1/workspaces/{ws_id}/leads/{converted_lead.id}",
        json={"status": "working"},
    )
    assert patch_already_converted.status_code == 422
    assert patch_already_converted.json()["error"]["code"] == "lead_already_converted"

    assert working_lead.status == LeadStatus.WORKING.value
    assert unqualified_lead.status == LeadStatus.UNQUALIFIED.value
    assert converted_lead.status == LeadStatus.CONVERTED.value
