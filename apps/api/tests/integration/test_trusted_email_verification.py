"""Regression tests for authoritative server-side Supabase Auth email verification."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from revdesk_api.api.v1.endpoints.invitations import (
    get_email_verifier as get_invitation_email_verifier,
)
from revdesk_api.api.v1.endpoints.me import get_email_verifier
from revdesk_api.api.v1.endpoints.workspaces import get_invitation_dispatcher
from revdesk_api.core.config import Settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.permissions import InvitationStatus, MembershipStatus, WorkspaceRole
from revdesk_api.db.session import get_db_session
from revdesk_api.dependencies.workspace import WorkspaceContext
from revdesk_api.integrations.supabase_admin import (
    EmailVerificationUnavailableError,
    InvitationDeliveryError,
    InvitationDispatchResult,
    SupabaseAdminUserVerifier,
)
from revdesk_api.main import create_app
from revdesk_api.schemas.auth import AuthenticatedPrincipal
from revdesk_api.services import workspaces as workspace_services
from revdesk_api.services.workspaces import InvitationService, ProfileService

TEST_JWT_SECRET = "test-trusted-email-hs256-jwt-secret-32b"


def _make_settings(**overrides: Any) -> Settings:
    params: dict[str, Any] = {
        "_env_file": None,
        "app_env": "test",
        "supabase_url": "https://project.supabase.co",
        "supabase_jwt_algorithms": "HS256",
        "supabase_jwt_secret": TEST_JWT_SECRET,
        "supabase_secret_key": "sb_secret_test_admin_key",
    }
    params.update(overrides)
    return Settings(**params)


def _make_jwt(
    *,
    user_id: UUID,
    email: str | None = "user@example.com",
    extra: dict[str, Any] | None = None,
) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": "https://project.supabase.co/auth/v1",
        "aud": "authenticated",
        "exp": now + 600,
        "iat": now,
        "role": "authenticated",
    }
    if email is not None:
        payload["email"] = email
    if extra:
        payload.update(extra)
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


class _NoOpDispatcher:
    async def send_invitation(
        self,
        *,
        email: str,
        redirect_to: str,
        workspace_name: str,
    ) -> InvitationDispatchResult:
        return InvitationDispatchResult(email_sent=True, delivery_status="sent")


async def test_authoritative_supabase_admin_user_confirmed_succeeds() -> None:
    """Authoritative Supabase Admin API response with email_confirmed_at verifies user."""
    user_id = uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/auth/v1/admin/users/{user_id}"
        assert request.headers["Authorization"] == "Bearer sb_secret_test_admin_key"
        return httpx.Response(
            200,
            json={
                "id": str(user_id),
                "email": "User@Example.com",
                "email_confirmed_at": "2026-12-10T10:00:00Z",
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        status = await verifier.verify_user_email(
            user_id=user_id,
            expected_email="user@example.com",
        )

    assert status.user_id == user_id
    assert status.email == "user@example.com"
    assert status.email_verified is True
    assert status.identity_mismatch is False
    assert status.email_confirmed_at is not None


async def test_null_email_confirmed_at_is_rejected_even_if_jwt_user_metadata_claims_verified() -> (
    None
):
    """Null email_confirmed_at rejects invitation acceptance regardless of user_metadata."""
    user_id = uuid4()
    session = AsyncMock()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "user@example.com",
                    "email_confirmed_at": None,
                    "user_metadata": {"email_verified": True},
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            session,
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="user@example.com",
            email_verified=False,
            claims={"user_metadata": {"email_verified": True}},
        )
        with pytest.raises(AppError) as exc:
            await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert exc.value.status_code == 403
    assert exc.value.code == "email_not_verified"


async def test_different_user_id_from_admin_api_is_rejected() -> None:
    """Mismatched user ID returned by Auth Admin API is rejected with 403."""
    user_id = uuid4()
    other_id = uuid4()
    session = AsyncMock()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(other_id),
                    "email": "user@example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            session,
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="user@example.com",
            email_verified=True,
        )
        with pytest.raises(AppError) as exc:
            await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert exc.value.status_code == 403
    assert exc.value.code == "email_verification_mismatch"


async def test_mismatched_normalized_email_from_admin_api_is_rejected() -> None:
    """Mismatched normalized email returned by Auth Admin API is rejected with 403."""
    user_id = uuid4()
    session = AsyncMock()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "different@example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            session,
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="user@example.com",
            email_verified=True,
        )
        with pytest.raises(AppError) as exc:
            await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert exc.value.status_code == 403
    assert exc.value.code == "email_verification_mismatch"


async def test_admin_api_network_failure_fails_closed() -> None:
    """Network failures contacting Supabase Auth Admin API fail closed with 503."""
    user_id = uuid4()
    session = AsyncMock()

    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(failing_handler)) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            session,
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="user@example.com",
            email_verified=True,
        )
        with pytest.raises(AppError) as exc:
            await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert exc.value.status_code == 503
    assert exc.value.code == "email_verification_unavailable"


@pytest.mark.parametrize("status_code", [401, 404, 500, 502, 503])
async def test_admin_api_error_status_fails_closed(status_code: int) -> None:
    """Non-200 responses from Supabase Auth Admin API fail closed with 503."""
    user_id = uuid4()
    session = AsyncMock()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(status_code, json={"error": "failure"})
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            session,
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="user@example.com",
            email_verified=True,
        )
        with pytest.raises(AppError) as exc:
            await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert exc.value.status_code == 503
    assert exc.value.code == "email_verification_unavailable"


async def test_missing_admin_credentials_fails_closed_even_with_jwt_claims() -> None:
    """Missing SUPABASE_SECRET_KEY cannot permit invitation acceptance."""
    user_id = uuid4()
    settings = _make_settings(supabase_secret_key=None)
    verifier = SupabaseAdminUserVerifier(settings=settings)

    with pytest.raises(EmailVerificationUnavailableError):
        await verifier.verify_user_email(user_id=user_id, expected_email="user@example.com")

    app = create_app(settings)
    app.dependency_overrides[get_db_session] = lambda: AsyncMock()
    app.dependency_overrides[get_invitation_dispatcher] = lambda: _NoOpDispatcher()

    token = _make_jwt(
        user_id=user_id,
        email="user@example.com",
        extra={
            "email_verified": True,
            "user_metadata": {"email_verified": True},
        },
    )
    client = TestClient(app)
    response = client.post(
        "/api/v1/invitations/accept",
        headers={"Authorization": f"Bearer {token}"},
        json={"token": "raw-invitation-token-12345"},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "email_verification_unavailable"


async def test_me_endpoint_never_reports_verified_from_user_metadata() -> None:
    """GET /api/v1/me reports unverified or unavailable when Admin API does not confirm."""
    user_id = uuid4()
    now = datetime.now(tz=UTC)

    class _FakeProfile:
        id = user_id
        display_name = "Alice Example"
        avatar_url = None
        created_at = now
        updated_at = now

    class _FakeSession:
        def begin(self) -> Any:
            return self

        async def __aenter__(self) -> _FakeSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def execute(self, *args: object, **kwargs: object) -> Any:
            class _Res:
                def scalar_one_or_none(self) -> Any:
                    return _FakeProfile()

                def all(self) -> list[Any]:
                    return []

            return _Res()

    principal = AuthenticatedPrincipal(
        user_id=user_id,
        email="alice@example.com",
        email_verified=False,
        claims={"user_metadata": {"email_verified": True, "display_name": "Alice Example"}},
    )

    # 1. Admin API returns null email_confirmed_at -> email_verified=False, status='unverified'.
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "alice@example.com",
                    "email_confirmed_at": None,
                    "user_metadata": {"email_verified": True},
                },
            )
        )
    ) as unconfirmed_http:
        verifier = SupabaseAdminUserVerifier(
            settings=_make_settings(), http_client=unconfirmed_http
        )
        me_unverified = await ProfileService(_FakeSession(), email_verifier=verifier).get_me(
            principal
        )
        assert me_unverified.email_verified is False
        assert me_unverified.email_verification_status == "unverified"
        assert me_unverified.profile.display_name == "Alice Example"

    # 2. Missing admin credentials -> email_verified=False, status='unavailable'.
    unconfigured_verifier = SupabaseAdminUserVerifier(
        settings=_make_settings(supabase_secret_key=None)
    )
    me_unavailable = await ProfileService(
        _FakeSession(),
        email_verifier=unconfigured_verifier,
    ).get_me(principal)
    assert me_unavailable.email_verified is False
    assert me_unavailable.email_verification_status == "unavailable"

    # 3. Confirmed email_confirmed_at -> email_verified=True, status='verified'.
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "alice@example.com",
                    "email_confirmed_at": (now - timedelta(minutes=5)).isoformat(),
                },
            )
        )
    ) as confirmed_http:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=confirmed_http)
        me_verified = await ProfileService(_FakeSession(), email_verifier=verifier).get_me(
            principal
        )
        assert me_verified.email_verified is True
        assert me_verified.email_verification_status == "verified"

    # 4. Also ensure /api/v1/me route accepts dependency override cleanly.
    settings = _make_settings(supabase_secret_key=None)
    app = create_app(settings)
    app.dependency_overrides[get_db_session] = lambda: _FakeSession()
    app.dependency_overrides[get_email_verifier] = lambda: unconfigured_verifier
    client = TestClient(app)
    spoof_jwt = _make_jwt(
        user_id=user_id,
        email="alice@example.com",
        extra={"user_metadata": {"email_verified": True}},
    )
    resp = client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {spoof_jwt}"},
    )
    assert resp.status_code == 200
    assert resp.json()["email_verified"] is False
    assert resp.json()["email_verification_status"] == "unavailable"


@pytest.mark.parametrize(
    "payload_kind",
    [
        "non_json",
        "non_dict",
        "missing_id",
        "invalid_id",
        "invalid_email_confirmed_at",
    ],
)
async def test_unexpected_admin_api_payloads_fail_closed(
    payload_kind: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Malformed or unexpected Supabase Admin API payloads fail closed without leaking secrets."""
    user_id = uuid4()
    settings = _make_settings()

    def handler(request: httpx.Request) -> httpx.Response:
        if payload_kind == "non_json":
            return httpx.Response(200, text="<html>upstream gateway error</html>")
        if payload_kind == "non_dict":
            return httpx.Response(200, json=["unexpected-list"])
        if payload_kind == "missing_id":
            return httpx.Response(
                200,
                json={"email": "user@example.com", "email_confirmed_at": "2026-12-10T10:00:00Z"},
            )
        if payload_kind == "invalid_id":
            return httpx.Response(
                200,
                json={
                    "id": "not-a-uuid",
                    "email": "user@example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        return httpx.Response(
            200,
            json={
                "id": str(user_id),
                "email": "user@example.com",
                "email_confirmed_at": "not-an-iso-timestamp",
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=settings, http_client=http_client)
        app = create_app(settings)
        app.dependency_overrides[get_db_session] = lambda: AsyncMock()
        app.dependency_overrides[get_invitation_dispatcher] = lambda: _NoOpDispatcher()
        app.dependency_overrides[get_invitation_email_verifier] = lambda: verifier

        token = _make_jwt(
            user_id=user_id,
            email="user@example.com",
            extra={"email_verified": True, "user_metadata": {"email_verified": True}},
        )
        client = TestClient(app)
        response = client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token}"},
            json={"token": "raw-invitation-token-12345"},
        )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "email_verification_unavailable"
    assert "sb_secret_test_admin_key" not in response.text
    assert "sb_secret_test_admin_key" not in caplog.text


async def test_verified_invitation_acceptance_via_admin_api_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Authoritative email_confirmed_at permits invitation acceptance even without JWT claim."""
    user_id = uuid4()
    workspace_id = uuid4()
    invitation_id = uuid4()
    now = datetime.now(tz=UTC)

    class _FakeTxSession:
        def begin(self) -> _FakeTxSession:
            return self

        async def __aenter__(self) -> _FakeTxSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def flush(self) -> None:
            return None

    invitation = SimpleNamespace(
        id=invitation_id,
        workspace_id=workspace_id,
        email="invited@example.com",
        role=WorkspaceRole.SALES_REP.value,
        status=InvitationStatus.PENDING.value,
        expires_at=now + timedelta(hours=24),
        accepted_at=None,
        accepted_by=None,
        updated_at=now,
    )

    class _FakeInvRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def lookup_for_acceptance(self, token_hash: str) -> Any:
            return SimpleNamespace(id=invitation_id, workspace_id=workspace_id)

        async def get_by_id(
            self,
            *,
            workspace_id: UUID,
            invitation_id: UUID,
            for_update: bool = False,
        ) -> Any:
            return invitation

    class _FakeWsRepo:
        def __init__(self, session: object) -> None:
            self._session = session
            self.created_membership: tuple[UUID, UUID, str, str] | None = None

        async def get_membership(self, *, workspace_id: UUID, user_id: UUID) -> None:
            return None

        async def create_membership(
            self,
            *,
            workspace_id: UUID,
            user_id: UUID,
            role: str,
            status: str,
        ) -> None:
            self.created_membership = (workspace_id, user_id, role, status)

    class _FakeProfileRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def ensure_profile(self, *, user_id: UUID, display_name: str | None) -> None:
            return None

    monkeypatch.setattr(
        workspace_services,
        "set_transaction_context",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(workspace_services, "InvitationRepository", _FakeInvRepo)
    monkeypatch.setattr(workspace_services, "WorkspaceRepository", _FakeWsRepo)
    monkeypatch.setattr(workspace_services, "ProfileRepository", _FakeProfileRepo)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "Invited@Example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            _FakeTxSession(),  # type: ignore[arg-type]
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        # Standard Supabase JWT lacks top-level email_verified, yet Admin API confirms it.
        principal = AuthenticatedPrincipal(
            user_id=user_id,
            email="invited@example.com",
            email_verified=False,
        )
        result = await service.accept_invitation(principal, "raw-invitation-token-12345")

    assert result.workspace_id == workspace_id
    assert result.invitation_id == invitation_id
    assert result.role == WorkspaceRole.SALES_REP
    assert result.status == MembershipStatus.ACTIVE
    assert invitation.status == InvitationStatus.ACCEPTED.value
    assert invitation.accepted_by == user_id


@pytest.mark.parametrize(
    "jwt_extra",
    [
        {"email_verified": True},
        {"app_metadata": {"email_verified": True}},
        {"user_metadata": {"email_verified": True}},
    ],
)
async def test_unconfirmed_admin_record_blocks_accept_and_pending_even_with_jwt_claims(
    jwt_extra: dict[str, Any],
) -> None:
    """Authoritative Admin null email_confirmed_at rejects all invitation endpoints."""
    user_id = uuid4()
    settings = _make_settings()
    mock_session = AsyncMock()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "user@example.com",
                    "email_confirmed_at": None,
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=settings, http_client=http_client)
        app = create_app(settings)
        app.dependency_overrides[get_db_session] = lambda: mock_session
        app.dependency_overrides[get_invitation_dispatcher] = lambda: _NoOpDispatcher()
        app.dependency_overrides[get_invitation_email_verifier] = lambda: verifier

        token = _make_jwt(user_id=user_id, email="user@example.com", extra=jwt_extra)
        client = TestClient(app)

        pending_resp = client.get(
            "/api/v1/invitations/pending",
            headers={"Authorization": f"Bearer {token}"},
        )
        accept_token_resp = client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token}"},
            json={"token": "raw-invitation-token-12345"},
        )
        accept_id_resp = client.post(
            f"/api/v1/invitations/{uuid4()}/accept",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert pending_resp.status_code == 403
    assert pending_resp.json()["error"]["code"] == "email_not_verified"
    assert accept_token_resp.status_code == 403
    assert accept_token_resp.json()["error"]["code"] == "email_not_verified"
    assert accept_id_resp.status_code == 403
    assert accept_id_resp.json()["error"]["code"] == "email_not_verified"
    mock_session.begin.assert_not_called()


async def test_pending_invitations_list_returns_verified_recipients_invites(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verified users receive their pending invitations via GET /api/v1/invitations/pending."""
    user_id = uuid4()
    workspace_id = uuid4()
    invitation_id = uuid4()
    now = datetime.now(tz=UTC)

    class _FakeTxSession:
        def begin(self) -> _FakeTxSession:
            return self

        async def __aenter__(self) -> _FakeTxSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

    class _FakeInvRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def list_pending_for_verified_email(self, verified_email: str) -> list[Any]:
            assert verified_email == "invitee@example.com"
            return [
                SimpleNamespace(
                    id=invitation_id,
                    workspace_id=workspace_id,
                    workspace_name="Acme Corp",
                    workspace_slug="acme-corp",
                    email="invitee@example.com",
                    role=WorkspaceRole.MANAGER.value,
                    expires_at=now + timedelta(hours=24),
                    created_at=now,
                )
            ]

    monkeypatch.setattr(workspace_services, "set_transaction_context", AsyncMock(return_value=None))
    monkeypatch.setattr(workspace_services, "InvitationRepository", _FakeInvRepo)

    settings = _make_settings()
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "Invitee@Example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        )
    ) as http_client:
        verifier = SupabaseAdminUserVerifier(settings=settings, http_client=http_client)
        app = create_app(settings)
        app.dependency_overrides[get_db_session] = lambda: _FakeTxSession()
        app.dependency_overrides[get_invitation_email_verifier] = lambda: verifier

        token = _make_jwt(user_id=user_id, email="invitee@example.com")
        client = TestClient(app)
        resp = client.get(
            "/api/v1/invitations/pending",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["id"] == str(invitation_id)
    assert items[0]["workspace_name"] == "Acme Corp"
    assert items[0]["role"] == "manager"
    assert "token_hash" not in items[0]


async def test_resend_invitation_dispatch_failure_triggers_transaction_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Supabase dispatch failure during resend raises 502 and rolls back cleanly."""
    owner_id = uuid4()
    workspace_id = uuid4()
    invitation_id = uuid4()
    now = datetime.now(tz=UTC)
    rolled_back = False

    class _RollbackTrackingSession:
        def begin(self) -> _RollbackTrackingSession:
            return self

        async def __aenter__(self) -> _RollbackTrackingSession:
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
            nonlocal rolled_back
            if exc_type is not None:
                rolled_back = True

        async def flush(self) -> None:
            return None

    previous_inv = SimpleNamespace(
        id=invitation_id,
        workspace_id=workspace_id,
        email="teammate@example.com",
        role=WorkspaceRole.ADMIN.value,
        status=InvitationStatus.EXPIRED.value,
        expires_at=now - timedelta(hours=1),
        updated_at=now,
    )

    class _FakeRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def get_by_id(
            self,
            *,
            workspace_id: UUID,
            invitation_id: UUID,
            for_update: bool = False,
        ) -> Any:
            return previous_inv

        async def create(self, **kwargs: Any) -> Any:
            return SimpleNamespace(
                id=uuid4(),
                workspace_id=workspace_id,
                email=kwargs["email"],
                role=kwargs["role"],
                invited_by=owner_id,
                status=InvitationStatus.PENDING.value,
                expires_at=kwargs["expires_at"],
                accepted_at=None,
                revoked_at=None,
                created_at=now,
            )

    class _FailingDispatcher:
        async def send_invitation(self, **kwargs: Any) -> InvitationDispatchResult:
            raise InvitationDeliveryError("Simulated dispatch error")

    monkeypatch.setattr(workspace_services, "set_transaction_context", AsyncMock(return_value=None))
    monkeypatch.setattr(workspace_services, "InvitationRepository", _FakeRepo)

    tx_session = _RollbackTrackingSession()
    context = WorkspaceContext(
        session=tx_session,  # type: ignore[arg-type]
        principal=AuthenticatedPrincipal(user_id=owner_id, email="owner@example.com"),
        workspace=SimpleNamespace(id=workspace_id, name="Acme Corp"),  # type: ignore[arg-type]
        membership=SimpleNamespace(role=WorkspaceRole.OWNER.value),  # type: ignore[arg-type]
        role=WorkspaceRole.OWNER,
    )
    service = InvitationService(
        tx_session,  # type: ignore[arg-type]
        _make_settings(),
        _FailingDispatcher(),
    )

    with pytest.raises(AppError) as exc:
        await service.resend_invitation(context, invitation_id)

    assert exc.value.status_code == 502
    assert exc.value.code == "invitation_delivery_failed"
    assert rolled_back is True


async def test_membership_flush_error_rolls_back_invitation_acceptance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Database failure after membership insert rolls back invitation consumption."""
    user_id = uuid4()
    workspace_id = uuid4()
    invitation_id = uuid4()
    now = datetime.now(tz=UTC)
    rolled_back = False

    class _RollbackTrackingSession:
        def begin(self) -> _RollbackTrackingSession:
            return self

        async def __aenter__(self) -> _RollbackTrackingSession:
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
            nonlocal rolled_back
            if exc_type is not None:
                rolled_back = True

        async def flush(self) -> None:
            raise RuntimeError("Simulated DB flush error after membership creation")

    invitation = SimpleNamespace(
        id=invitation_id,
        workspace_id=workspace_id,
        email="invited@example.com",
        role=WorkspaceRole.SALES_REP.value,
        status=InvitationStatus.PENDING.value,
        expires_at=now + timedelta(hours=24),
        accepted_at=None,
        accepted_by=None,
        updated_at=now,
    )

    class _FakeInvRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def lookup_for_acceptance_by_id(
            self,
            *,
            invitation_id: UUID,
            verified_email: str,
        ) -> Any:
            return SimpleNamespace(id=invitation_id, workspace_id=workspace_id)

        async def get_by_id(self, **kwargs: Any) -> Any:
            return invitation

    class _FakeWsRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def get_membership(self, **kwargs: Any) -> None:
            return None

        async def create_membership(self, **kwargs: Any) -> None:
            return None

    class _FakeProfileRepo:
        def __init__(self, session: object) -> None:
            self._session = session

        async def ensure_profile(self, **kwargs: Any) -> None:
            return None

    monkeypatch.setattr(workspace_services, "set_transaction_context", AsyncMock(return_value=None))
    monkeypatch.setattr(workspace_services, "InvitationRepository", _FakeInvRepo)
    monkeypatch.setattr(workspace_services, "WorkspaceRepository", _FakeWsRepo)
    monkeypatch.setattr(workspace_services, "ProfileRepository", _FakeProfileRepo)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "invited@example.com",
                    "email_confirmed_at": "2026-12-10T10:00:00Z",
                },
            )
        )
    ) as http_client:
        tx_session = _RollbackTrackingSession()
        verifier = SupabaseAdminUserVerifier(settings=_make_settings(), http_client=http_client)
        service = InvitationService(
            tx_session,  # type: ignore[arg-type]
            _make_settings(),
            _NoOpDispatcher(),
            email_verifier=verifier,
        )
        principal = AuthenticatedPrincipal(user_id=user_id, email="invited@example.com")
        with pytest.raises(RuntimeError, match="Simulated DB flush error"):
            await service.accept_invitation_by_id(principal, invitation_id)

    assert rolled_back is True
