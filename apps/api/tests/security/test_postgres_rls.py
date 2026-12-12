"""Real PostgreSQL RLS, runtime-role, and cross-tenant isolation tests.

Requires ``TEST_DATABASE_ADMIN_URL`` (superuser/migration connection) pointing to a
disposable PostgreSQL database. Never substitutes mocks for database RLS verification.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from revdesk_api.api.v1.endpoints.me import get_email_verifier
from revdesk_api.api.v1.endpoints.workspaces import get_invitation_dispatcher
from revdesk_api.core.config import Settings
from revdesk_api.core.security import hash_invitation_token
from revdesk_api.db.session import get_async_engine, set_transaction_context
from revdesk_api.integrations.supabase_admin import (
    InvitationDeliveryError,
    InvitationDispatchResult,
    SupabaseAdminUserVerifier,
)
from revdesk_api.main import create_app

TEST_ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL")
pytestmark = pytest.mark.skipif(
    not TEST_ADMIN_URL,
    reason=(
        "TEST_DATABASE_ADMIN_URL is not set; "
        "real PostgreSQL RLS tests require a disposable Postgres DB"
    ),
)

REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATION_0001 = REPO_ROOT / "supabase" / "migrations" / "0001_revdesk_schema.sql"
MIGRATION_0002 = REPO_ROOT / "supabase" / "migrations" / "0002_identity_workspace_security.sql"
MIGRATION_0003 = (
    REPO_ROOT / "supabase" / "migrations" / "0003_pending_invitations_for_verified_email.sql"
)
MIGRATION_0004 = REPO_ROOT / "supabase" / "migrations" / "0004_leads_management.sql"
RUNTIME_ROLE_SQL = REPO_ROOT / "supabase" / "manual" / "runtime-role-template.sql"

TEST_JWT_SECRET = "test-postgres-rls-hs256-jwt-secret-32b"
TEST_RUNTIME_PASSWORD = "revdesk_runtime_test_password_only"


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split SQL script into executable statements while preserving $$ blocks."""
    statements: list[str] = []
    current: list[str] = []
    in_dollar_quote = False
    i = 0
    length = len(sql_text)

    while i < length:
        if sql_text[i : i + 2] == "--" and not in_dollar_quote:
            newline = sql_text.find("\n", i)
            if newline == -1:
                break
            i = newline + 1
            continue

        if sql_text[i : i + 2] == "$$":
            in_dollar_quote = not in_dollar_quote
            current.append("$$")
            i += 2
            continue

        ch = sql_text[i]
        if ch == ";" and not in_dollar_quote:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
        else:
            current.append(ch)
        i += 1

    trailing = "".join(current).strip()
    if trailing:
        statements.append(trailing)
    return statements


def _make_runtime_url(admin_url: str) -> str:
    parsed = urlparse(admin_url)
    host_part = parsed.hostname or "127.0.0.1"
    port_part = f":{parsed.port}" if parsed.port else ""
    db_name = parsed.path.lstrip("/") or "postgres"
    return (
        f"{parsed.scheme}://revdesk_runtime:{TEST_RUNTIME_PASSWORD}"
        f"@{host_part}{port_part}/{db_name}"
    )


def _make_token(
    *,
    user_id: UUID,
    email: str | None,
    email_verified: bool = True,
) -> str:
    now = int(time.time())
    payload: dict[str, object] = {
        "sub": str(user_id),
        "iss": "https://project.supabase.co/auth/v1",
        "aud": "authenticated",
        "exp": now + 600,
        "iat": now,
        "role": "authenticated",
        "email_verified": email_verified,
    }
    if email is not None:
        payload["email"] = email
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


class RecordingDispatcher:
    """Test invitation dispatcher capturing redirect URLs and simulating delivery outcomes."""

    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.sent: list[dict[str, str]] = []

    async def send_invitation(
        self,
        *,
        email: str,
        redirect_to: str,
        workspace_name: str,
    ) -> InvitationDispatchResult:
        if self.should_fail:
            raise InvitationDeliveryError("Simulated Supabase invite failure")
        self.sent.append(
            {
                "email": email,
                "redirect_to": redirect_to,
                "workspace_name": workspace_name,
            }
        )
        return InvitationDispatchResult(email_sent=True, delivery_status="sent")

    def latest_token(self) -> str:
        redirect_to = self.sent[-1]["redirect_to"]
        query = parse_qs(urlparse(redirect_to).query)
        return query["token"][0]


@pytest_asyncio.fixture(scope="function")
async def pg_environment() -> AsyncIterator[dict[str, object]]:
    """Apply migrations and least-privilege runtime role on a disposable PostgreSQL DB."""
    assert TEST_ADMIN_URL is not None
    admin_engine = create_async_engine(TEST_ADMIN_URL, echo=False)

    async with admin_engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conn.execute(text("DROP SCHEMA IF EXISTS private CASCADE"))
        await conn.execute(text("DROP SCHEMA IF EXISTS auth CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
        await conn.execute(text("CREATE SCHEMA auth"))
        await conn.execute(text("CREATE TABLE auth.users (id uuid PRIMARY KEY, email text UNIQUE)"))
        await conn.execute(
            text(
                "DO $$ BEGIN "
                "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') "
                "THEN CREATE ROLE anon NOLOGIN; END IF; "
                "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') "
                "THEN CREATE ROLE authenticated NOLOGIN; END IF; "
                "END $$;"
            )
        )

        for migration_path in (MIGRATION_0001, MIGRATION_0002, MIGRATION_0003, MIGRATION_0004):
            sql_text = migration_path.read_text(encoding="utf-8")
            for stmt in _split_sql_statements(sql_text):
                await conn.execute(text(stmt))

        await conn.execute(
            text(
                "DO $$ BEGIN "
                "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'revdesk_runtime') THEN "
                "  REVOKE ALL PRIVILEGES ON SCHEMA public, private FROM revdesk_runtime; "
                "  DROP OWNED BY revdesk_runtime; "
                "  DROP ROLE revdesk_runtime; "
                "END IF; "
                "END $$;"
            )
        )
        role_sql = RUNTIME_ROLE_SQL.read_text(encoding="utf-8").replace(
            "REPLACE_WITH_A_LONG_RANDOM_SECRET_OUTSIDE_GIT",
            TEST_RUNTIME_PASSWORD,
        )
        for stmt in _split_sql_statements(role_sql):
            await conn.execute(text(stmt))

        user_a = uuid4()
        user_b = uuid4()
        user_c = uuid4()
        for uid, email in (
            (user_a, "owner-a@example.com"),
            (user_b, "member-b@example.com"),
            (user_c, "outsider-c@example.com"),
        ):
            await conn.execute(
                text("INSERT INTO auth.users (id, email) VALUES (:id, :email)"),
                {"id": uid, "email": email},
            )

    runtime_url = _make_runtime_url(TEST_ADMIN_URL)
    runtime_engine = create_async_engine(
        runtime_url,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
    )

    try:
        yield {
            "admin_engine": admin_engine,
            "runtime_engine": runtime_engine,
            "runtime_url": runtime_url,
            "user_a": user_a,
            "user_b": user_b,
            "user_c": user_c,
        }
    finally:
        get_async_engine.cache_clear()
        await runtime_engine.dispose()
        await admin_engine.dispose()


def _build_api_client(
    runtime_url: str,
    dispatcher: RecordingDispatcher,
    email_verifier: SupabaseAdminUserVerifier | None = None,
) -> httpx.AsyncClient:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret=TEST_JWT_SECRET,
        database_url=runtime_url,
        database_pool_size=1,
        database_max_overflow=0,
    )
    app = create_app(settings)
    app.dependency_overrides[get_invitation_dispatcher] = lambda: dispatcher
    if email_verifier is not None:
        app.dependency_overrides[get_email_verifier] = lambda: email_verifier
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://localhost",
    )


async def test_runtime_role_is_least_privilege_and_definer_is_restricted(
    pg_environment: dict[str, object],
) -> None:
    """Verify revdesk_runtime is non-superuser, non-owner, nobypassrls, and helper is pinned."""
    admin_engine = pg_environment["admin_engine"]
    assert isinstance(admin_engine, AsyncEngine)

    async with admin_engine.connect() as conn:
        role_row = (
            await conn.execute(
                text(
                    "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb "
                    "FROM pg_roles WHERE rolname = 'revdesk_runtime'"
                )
            )
        ).one()
        assert tuple(role_row) == (False, False, False, False)

        owned_tables = (
            await conn.execute(
                text(
                    "SELECT count(*) FROM pg_tables "
                    "WHERE schemaname = 'public' AND tableowner = 'revdesk_runtime'"
                )
            )
        ).scalar_one()
        assert owned_tables == 0

        proc_row = (
            await conn.execute(
                text(
                    "SELECT p.prosecdef, p.proconfig, pg_get_userbyid(p.proowner) "
                    "FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid = p.pronamespace "
                    "WHERE n.nspname = 'private' "
                    "AND p.proname = 'lookup_invitation_for_acceptance'"
                )
            )
        ).one()
        assert proc_row[0] is True
        assert any("search_path=" in item for item in proc_row[1])
        assert proc_row[2] != "revdesk_runtime"

        priv_row = (
            await conn.execute(
                text(
                    "SELECT "
                    "  has_function_privilege("
                    "    'anon', 'private.lookup_invitation_for_acceptance(text)', 'EXECUTE'"
                    "  ), "
                    "  has_function_privilege("
                    "    'authenticated', 'private.lookup_invitation_for_acceptance(text)', "
                    "    'EXECUTE'"
                    "  ), "
                    "  has_function_privilege("
                    "    'revdesk_runtime', 'private.lookup_invitation_for_acceptance(text)', "
                    "    'EXECUTE'"
                    "  )"
                )
            )
        ).one()
        assert tuple(priv_row) == (False, False, True)

        for fn_sig in (
            "private.list_pending_invitations_for_verified_email(text)",
            "private.lookup_invitation_for_acceptance_by_id(uuid, text)",
        ):
            fn_priv = (
                await conn.execute(
                    text(
                        "SELECT "
                        f"  has_function_privilege('anon', '{fn_sig}', 'EXECUTE'), "
                        f"  has_function_privilege('authenticated', '{fn_sig}', 'EXECUTE'), "
                        f"  has_function_privilege('revdesk_runtime', '{fn_sig}', 'EXECUTE')"
                    )
                )
            ).one()
            assert tuple(fn_priv) == (False, False, True)


async def test_rls_denies_missing_context_isolates_workspaces_and_prevents_pool_leak(
    pg_environment: dict[str, object],
) -> None:
    """Verify fail-closed RLS, cross-workspace FK rejection, profile visibility, and pool reset."""
    admin_engine = pg_environment["admin_engine"]
    runtime_engine = pg_environment["runtime_engine"]
    user_a = pg_environment["user_a"]
    user_b = pg_environment["user_b"]
    user_c = pg_environment["user_c"]
    assert isinstance(admin_engine, AsyncEngine)
    assert isinstance(runtime_engine, AsyncEngine)
    assert isinstance(user_a, UUID)
    assert isinstance(user_b, UUID)
    assert isinstance(user_c, UUID)

    ws_a = uuid4()
    ws_b = uuid4()
    stage_b = uuid4()
    company_b = uuid4()

    async with admin_engine.begin() as conn:
        for uid, name in ((user_a, "Owner A"), (user_b, "Member B"), (user_c, "Outsider C")):
            await conn.execute(
                text(
                    "INSERT INTO public.profiles (id, display_name) VALUES (:id, :name) "
                    "ON CONFLICT (id) DO NOTHING"
                ),
                {"id": uid, "name": name},
            )
        await conn.execute(
            text(
                "INSERT INTO public.workspaces (id, name, slug, created_by) "
                "VALUES (:id, 'Workspace A', :slug, :uid)"
            ),
            {"id": ws_a, "slug": f"ws-a-{ws_a.hex[:8]}", "uid": user_a},
        )
        await conn.execute(
            text(
                "INSERT INTO public.workspaces (id, name, slug, created_by) "
                "VALUES (:id, 'Workspace B', :slug, :uid)"
            ),
            {"id": ws_b, "slug": f"ws-b-{ws_b.hex[:8]}", "uid": user_c},
        )
        await conn.execute(
            text(
                "INSERT INTO public.workspace_memberships (workspace_id, user_id, role, status) "
                "VALUES (:ws_a, :u_a, 'owner', 'active'), "
                "       (:ws_a, :u_b, 'sales_rep', 'active'), "
                "       (:ws_b, :u_c, 'owner', 'active')"
            ),
            {"ws_a": ws_a, "ws_b": ws_b, "u_a": user_a, "u_b": user_b, "u_c": user_c},
        )
        await conn.execute(
            text(
                "INSERT INTO public.pipeline_stages (id, workspace_id, name, position) "
                "VALUES (:id, :ws_b, 'New', 0)"
            ),
            {"id": stage_b, "ws_b": ws_b},
        )
        await conn.execute(
            text(
                "INSERT INTO public.companies (id, workspace_id, name, created_by) "
                "VALUES (:id, :ws_b, 'Beta Corp', :u_c)"
            ),
            {"id": company_b, "ws_b": ws_b, "u_c": user_c},
        )

    runtime_factory = async_sessionmaker(runtime_engine, expire_on_commit=False)

    # 1. Missing both workspace and user context denies all tenant tables and profiles.
    count_queries = (
        "SELECT count(*) FROM public.workspaces",
        "SELECT count(*) FROM public.workspace_memberships",
        "SELECT count(*) FROM public.workspace_invitations",
        "SELECT count(*) FROM public.profiles",
        "SELECT count(*) FROM public.leads",
    )
    async with runtime_factory() as session, session.begin():
        for query_sql in count_queries:
            count = (await session.execute(text(query_sql))).scalar_one()
            assert count == 0

        with pytest.raises(DBAPIError):
            await session.execute(
                text(
                    "INSERT INTO public.workspaces (id, name, slug, created_by) "
                    "VALUES (:id, 'Unscoped', :slug, :uid)"
                ),
                {"id": uuid4(), "slug": f"unscoped-{uuid4().hex[:8]}", "uid": user_a},
            )

    # 2. Active workspace context (ws_a) isolates queries AND restricts profile visibility.
    async with runtime_factory() as session, session.begin():
        await set_transaction_context(session, user_id=user_a, workspace_id=ws_a)

        ws_ids = (await session.execute(text("SELECT id FROM public.workspaces"))).scalars().all()
        assert ws_ids == [ws_a]

        profile_ids = set(
            (await session.execute(text("SELECT id FROM public.profiles"))).scalars().all()
        )
        assert profile_ids == {user_a, user_b}
        assert user_c not in profile_ids

        res = await session.execute(
            text("UPDATE public.profiles SET display_name = 'Tampered' WHERE id = :u_b"),
            {"u_b": user_b},
        )
        assert res.rowcount == 0

        with pytest.raises(DBAPIError):
            await session.execute(
                text(
                    "INSERT INTO public.deals (workspace_id, name, pipeline_stage_id, created_by) "
                    "VALUES (:ws_a, 'Cross-Tenant Deal', :stage_b, :u_a)"
                ),
                {"ws_a": ws_a, "stage_b": stage_b, "u_a": user_a},
            )

    # 3. Connection-pool reuse test: pool_size=1 guarantees the exact same physical connection.
    async with runtime_factory() as session, session.begin():
        leaked_ws = (
            await session.execute(text("SELECT current_setting('app.workspace_id', true)"))
        ).scalar_one()
        assert leaked_ws in (None, "")
        ws_count = (
            await session.execute(text("SELECT count(*) FROM public.workspaces"))
        ).scalar_one()
        assert ws_count == 0

    # 4. User-only context (app.workspace_id NULL) returns only caller's profile & workspaces.
    async with runtime_factory() as session, session.begin():
        await set_transaction_context(session, user_id=user_a, workspace_id=None)
        profile_ids = (
            (await session.execute(text("SELECT id FROM public.profiles"))).scalars().all()
        )
        assert profile_ids == [user_a]
        ws_ids = (await session.execute(text("SELECT id FROM public.workspaces"))).scalars().all()
        assert ws_ids == [ws_a]


async def test_end_to_end_workspace_invitation_rbac_and_cross_tenant_api(
    pg_environment: dict[str, object],
) -> None:
    """Test atomic workspaces, invitations, RBAC boundaries, and cross-tenant denial via API."""
    runtime_url = pg_environment["runtime_url"]
    admin_engine = pg_environment["admin_engine"]
    user_a = pg_environment["user_a"]
    user_b = pg_environment["user_b"]
    user_c = pg_environment["user_c"]
    assert isinstance(runtime_url, str)
    assert isinstance(admin_engine, AsyncEngine)
    assert isinstance(user_a, UUID)
    assert isinstance(user_b, UUID)
    assert isinstance(user_c, UUID)

    dispatcher = RecordingDispatcher()
    unverified_user_ids: set[str] = set()

    def auth_admin_handler(request: httpx.Request) -> httpx.Response:
        target_id = request.url.path.rsplit("/", 1)[-1]
        emails = {
            str(user_a): "owner-a@example.com",
            str(user_b): "member-b@example.com",
            str(user_c): "outsider-c@example.com",
        }
        if target_id not in emails:
            return httpx.Response(404, json={"error": "not_found"})
        confirmed_at = None if target_id in unverified_user_ids else "2026-12-10T10:00:00Z"
        return httpx.Response(
            200,
            json={
                "id": target_id,
                "email": emails[target_id],
                "email_confirmed_at": confirmed_at,
                "user_metadata": {"email_verified": True},
            },
        )

    admin_http = httpx.AsyncClient(transport=httpx.MockTransport(auth_admin_handler))
    email_verifier = SupabaseAdminUserVerifier(
        settings=Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="test",
            supabase_url="https://project.supabase.co",
            supabase_secret_key="sb_secret_test_admin_key",
        ),
        http_client=admin_http,
    )

    token_a = _make_token(user_id=user_a, email="owner-a@example.com", email_verified=True)
    token_b_verified = _make_token(
        user_id=user_b,
        email="member-b@example.com",
        email_verified=True,
    )
    token_b_spoofed = _make_token(
        user_id=user_b,
        email="member-b@example.com",
        email_verified=False,
    )
    token_c = _make_token(user_id=user_c, email="outsider-c@example.com", email_verified=True)

    async with admin_http, _build_api_client(runtime_url, dispatcher, email_verifier) as client:
        me_resp = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token_a}"})
        assert me_resp.status_code == 200
        assert me_resp.json()["user_id"] == str(user_a)

        slug = f"acme-{uuid4().hex[:8]}"
        create_resp = await client.post(
            "/api/v1/workspaces",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "name": "Acme Advisory",
                "slug": f" {slug.upper()} ",
                "default_currency": "usd",
            },
        )
        assert create_resp.status_code == 201
        ws_id = create_resp.json()["id"]
        assert create_resp.json()["slug"] == slug
        assert create_resp.json()["role"] == "owner"

        dup_resp = await client.post(
            "/api/v1/workspaces",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"name": "Duplicate", "slug": slug},
        )
        assert dup_resp.status_code == 409
        assert dup_resp.json()["error"]["code"] == "slug_already_exists"

        # Outsider C cannot access Workspace A (even with forged X-Workspace-ID).
        denied_ws = await client.get(
            f"/api/v1/workspaces/{ws_id}",
            headers={"Authorization": f"Bearer {token_c}", "X-Workspace-ID": ws_id},
        )
        assert denied_ws.status_code == 403

        mismatch_ws = await client.get(
            f"/api/v1/workspaces/{ws_id}",
            headers={"Authorization": f"Bearer {token_a}", "X-Workspace-ID": str(uuid4())},
        )
        assert mismatch_ws.status_code == 400

        # Invitations: reject owner role and roll back cleanly on Supabase dispatch failure.
        bad_role_inv = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "member-b@example.com", "role": "owner"},
        )
        assert bad_role_inv.status_code == 422

        dispatcher.should_fail = True
        failed_dispatch = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "member-b@example.com", "role": "admin"},
        )
        assert failed_dispatch.status_code == 502
        dispatcher.should_fail = False

        inv_list_after_fail = await client.get(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert inv_list_after_fail.status_code == 200
        assert inv_list_after_fail.json() == []

        inv_resp = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "MEMBER-B@example.com", "role": "admin"},
        )
        assert inv_resp.status_code == 201
        invite_id = inv_resp.json()["invitation"]["id"]
        raw_invite_token = dispatcher.latest_token()

        assert "token_hash" not in inv_resp.json()["invitation"]
        assert raw_invite_token != invite_id

        dup_inv = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "member-b@example.com", "role": "sales_rep"},
        )
        assert dup_inv.status_code == 409

        # Wrong email, unverified email, and UUID-as-token must all be rejected.
        wrong_email_accept = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_c}"},
            json={"token": raw_invite_token},
        )
        assert wrong_email_accept.status_code == 403

        unverified_user_ids.add(str(user_b))
        unverified_accept = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_b_spoofed}"},
            json={"token": raw_invite_token},
        )
        assert unverified_accept.status_code == 403
        unverified_user_ids.remove(str(user_b))

        uuid_as_token_accept = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"token": invite_id},
        )
        assert uuid_as_token_accept.status_code == 404

        accept_resp = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"token": raw_invite_token},
        )
        assert accept_resp.status_code == 200
        assert accept_resp.json()["workspace_id"] == ws_id
        assert accept_resp.json()["role"] == "admin"

        reaccept_resp = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"token": raw_invite_token},
        )
        assert reaccept_resp.status_code == 409

        # Member list returns synced co-member profiles within the selected workspace.
        members_resp = await client.get(
            f"/api/v1/workspaces/{ws_id}/members",
            headers={"Authorization": f"Bearer {token_b_verified}"},
        )
        assert members_resp.status_code == 200
        member_ids = {item["user_id"] for item in members_resp.json()}
        assert member_ids == {str(user_a), str(user_b)}

        # Owner role protection & anti-self-escalation.
        admin_touch_owner = await client.patch(
            f"/api/v1/workspaces/{ws_id}/members/{user_a}",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"role": "sales_rep"},
        )
        assert admin_touch_owner.status_code == 403

        admin_touch_self = await client.patch(
            f"/api/v1/workspaces/{ws_id}/members/{user_b}",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"role": "owner"},
        )
        assert admin_touch_self.status_code == 403

        admin_del_owner = await client.delete(
            f"/api/v1/workspaces/{ws_id}/members/{user_a}",
            headers={"Authorization": f"Bearer {token_b_verified}"},
        )
        assert admin_del_owner.status_code == 403

        # Owner updates workspace settings and downgrades B to sales_rep.
        ws_patch = await client.patch(
            f"/api/v1/workspaces/{ws_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"name": "Acme RevOps"},
        )
        assert ws_patch.status_code == 200
        assert ws_patch.json()["name"] == "Acme RevOps"

        downgrade = await client.patch(
            f"/api/v1/workspaces/{ws_id}/members/{user_b}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"role": "sales_rep"},
        )
        assert downgrade.status_code == 200

        rep_invite = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"email": "outsider-c@example.com", "role": "sales_rep"},
        )
        assert rep_invite.status_code == 403

        rep_patch_ws = await client.patch(
            f"/api/v1/workspaces/{ws_id}",
            headers={"Authorization": f"Bearer {token_b_verified}"},
            json={"name": "Unauthorized Rename"},
        )
        assert rep_patch_ws.status_code == 403

        # Suspending B removes workspace access immediately.
        suspend_b = await client.patch(
            f"/api/v1/workspaces/{ws_id}/members/{user_b}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "suspended"},
        )
        assert suspend_b.status_code == 200

        b_list = await client.get(
            "/api/v1/workspaces",
            headers={"Authorization": f"Bearer {token_b_verified}"},
        )
        assert all(item["workspace_id"] != ws_id for item in b_list.json())

        b_detail = await client.get(
            f"/api/v1/workspaces/{ws_id}",
            headers={"Authorization": f"Bearer {token_b_verified}"},
        )
        assert b_detail.status_code == 403

        # Owner removes non-owner B cleanly.
        remove_b = await client.delete(
            f"/api/v1/workspaces/{ws_id}/members/{user_b}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert remove_b.status_code == 204

        # Revoked invitation returns 410.
        revoke_target = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "outsider-c@example.com", "role": "manager"},
        )
        assert revoke_target.status_code == 201
        rev_id = revoke_target.json()["invitation"]["id"]
        rev_token = dispatcher.latest_token()

        revoked_resp = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations/{rev_id}/revoke",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert revoked_resp.status_code == 200
        assert revoked_resp.json()["status"] == "revoked"

        accept_revoked = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_c}"},
            json={"token": rev_token},
        )
        assert accept_revoked.status_code == 410

        # Expired invitation returns 410 and allows re-inviting the same email cleanly.
        exp_target = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "outsider-c@example.com", "role": "sales_rep"},
        )
        assert exp_target.status_code == 201
        exp_id = exp_target.json()["invitation"]["id"]
        exp_token = dispatcher.latest_token()

        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE public.workspace_invitations SET expires_at = :past WHERE id = :id"),
                {"past": datetime.now(tz=UTC) - timedelta(hours=1), "id": UUID(exp_id)},
            )
            stored_hash = (
                await conn.execute(
                    text("SELECT token_hash FROM public.workspace_invitations WHERE id = :id"),
                    {"id": UUID(exp_id)},
                )
            ).scalar_one()
            assert stored_hash == hash_invitation_token(exp_token)
            assert stored_hash != exp_token

        accept_expired = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_c}"},
            json={"token": exp_token},
        )
        assert accept_expired.status_code == 410

        # Owner resends expired invitation safely -> fresh token without reusing old OTP/token.
        resend_resp = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations/{exp_id}/resend",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert resend_resp.status_code == 201
        resent_id = resend_resp.json()["invitation"]["id"]
        assert resent_id != exp_id
        resent_token = dispatcher.latest_token()
        assert resent_token != exp_token

        # Old expired token still rejected with 410 even after resend.
        reuse_old = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_c}"},
            json={"token": exp_token},
        )
        assert reuse_old.status_code == 410

        # Scenario B: Existing verified user discovers pending invitation & accepts by ID.
        # Cross-user probing of another user's pending invitation ID returns 404.
        wrong_user_probe = await client.post(
            f"/api/v1/invitations/{resent_id}/accept",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert wrong_user_probe.status_code == 404

        pending_c = await client.get(
            "/api/v1/invitations/pending",
            headers={"Authorization": f"Bearer {token_c}"},
        )
        assert pending_c.status_code == 200
        assert [item["id"] for item in pending_c.json()] == [resent_id]

        accept_by_id_c = await client.post(
            f"/api/v1/invitations/{resent_id}/accept",
            headers={"Authorization": f"Bearer {token_c}"},
        )
        assert accept_by_id_c.status_code == 200
        assert accept_by_id_c.json()["workspace_id"] == ws_id
        assert accept_by_id_c.json()["role"] == "sales_rep"

        # Duplicate acceptance via token or ID returns 409 without duplicate membership rows.
        dup_id_accept = await client.post(
            f"/api/v1/invitations/{resent_id}/accept",
            headers={"Authorization": f"Bearer {token_c}"},
        )
        assert dup_id_accept.status_code == 409
        dup_token_accept = await client.post(
            "/api/v1/invitations/accept",
            headers={"Authorization": f"Bearer {token_c}"},
            json={"token": resent_token},
        )
        assert dup_token_accept.status_code == 409

        async with admin_engine.begin() as conn:
            c_memberships = (
                await conn.execute(
                    text(
                        "SELECT count(*) FROM public.workspace_memberships "
                        "WHERE workspace_id = :ws_id AND user_id = :user_id"
                    ),
                    {"ws_id": UUID(ws_id), "user_id": user_c},
                )
            ).scalar_one()
            assert c_memberships == 1

        reinvite_after_cleanup = await client.post(
            f"/api/v1/workspaces/{ws_id}/invitations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "fresh-teammate@example.com", "role": "sales_rep"},
        )
        assert reinvite_after_cleanup.status_code == 201
        assert re.fullmatch(r"[0-9a-f]{64}", hash_invitation_token(exp_token))


async def test_postgres_leads_crud_filters_duplicates_and_rls(
    pg_environment: dict[str, object],
) -> None:
    """Verify public.leads RLS isolation, pool reset, RBAC, filters, duplicates, and archive."""
    admin_engine = pg_environment["admin_engine"]
    runtime_engine = pg_environment["runtime_engine"]
    runtime_url = pg_environment["runtime_url"]
    user_a = pg_environment["user_a"]
    user_b = pg_environment["user_b"]
    user_c = pg_environment["user_c"]
    assert isinstance(admin_engine, AsyncEngine)
    assert isinstance(runtime_engine, AsyncEngine)
    assert isinstance(runtime_url, str)
    assert isinstance(user_a, UUID)
    assert isinstance(user_b, UUID)
    assert isinstance(user_c, UUID)

    dispatcher = RecordingDispatcher()

    def auth_admin_handler(request: httpx.Request) -> httpx.Response:
        target_id = request.url.path.rsplit("/", 1)[-1]
        emails = {
            str(user_a): "owner-a@example.com",
            str(user_b): "member-b@example.com",
            str(user_c): "outsider-c@example.com",
        }
        return httpx.Response(
            200,
            json={
                "id": target_id,
                "email": emails[target_id],
                "email_confirmed_at": "2026-12-10T10:00:00Z",
            },
        )

    admin_http = httpx.AsyncClient(transport=httpx.MockTransport(auth_admin_handler))
    email_verifier = SupabaseAdminUserVerifier(
        settings=Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="test",
            supabase_url="https://project.supabase.co",
            supabase_secret_key="sb_secret_test_admin_key",
        ),
        http_client=admin_http,
    )

    token_a = _make_token(user_id=user_a, email="owner-a@example.com", email_verified=True)
    token_b = _make_token(user_id=user_b, email="member-b@example.com", email_verified=True)
    token_c = _make_token(user_id=user_c, email="outsider-c@example.com", email_verified=True)

    ws_a = uuid4()
    ws_b = uuid4()
    async with admin_engine.begin() as conn:
        for uid, name in ((user_a, "Owner A"), (user_b, "Rep B"), (user_c, "Owner C")):
            await conn.execute(
                text(
                    "INSERT INTO public.profiles (id, display_name) VALUES (:id, :name) "
                    "ON CONFLICT (id) DO NOTHING"
                ),
                {"id": uid, "name": name},
            )
        await conn.execute(
            text(
                "INSERT INTO public.workspaces (id, name, slug, created_by) "
                "VALUES (:ws_a, 'Workspace A', :slug_a, :u_a), "
                "       (:ws_b, 'Workspace B', :slug_b, :u_c)"
            ),
            {
                "ws_a": ws_a,
                "ws_b": ws_b,
                "slug_a": f"leads-a-{ws_a.hex[:8]}",
                "slug_b": f"leads-b-{ws_b.hex[:8]}",
                "u_a": user_a,
                "u_c": user_c,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO public.workspace_memberships (workspace_id, user_id, role, status) "
                "VALUES (:ws_a, :u_a, 'owner', 'active'), "
                "       (:ws_a, :u_b, 'sales_rep', 'active'), "
                "       (:ws_b, :u_c, 'owner', 'active')"
            ),
            {"ws_a": ws_a, "ws_b": ws_b, "u_a": user_a, "u_b": user_b, "u_c": user_c},
        )

    async with admin_http, _build_api_client(runtime_url, dispatcher, email_verifier) as client:
        # Owner A creates a lead in Workspace A.
        create_a1 = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "first_name": "Elena",
                "last_name": "Rostova",
                "email": "Elena@TargetCo.COM ",
                "phone": "+1 (415) 555-0142",
                "company_name": "TargetCo",
                "job_title": "VP Revenue",
                "source": "inbound",
                "status": "new",
                "notes": "Inbound enterprise request",
            },
        )
        assert create_a1.status_code == 201
        lead_a1 = create_a1.json()["lead"]
        assert lead_a1["full_name"] == "Elena Rostova"
        assert lead_a1["email"] == "elena@targetco.com"
        assert lead_a1["assigned_to"] == str(user_a)
        assert create_a1.json()["duplicate_candidates"] == []

        # Owner C creates a lead in Workspace B with the exact same email & phone.
        create_b1 = await client.post(
            f"/api/v1/workspaces/{ws_b}/leads",
            headers={"Authorization": f"Bearer {token_c}"},
            json={
                "full_name": "Elena Duplicate Other Tenant",
                "email": "elena@targetco.com",
                "phone": "1-415-555-0142",
                "company_name": "Other Tenant Co",
                "source": "website",
            },
        )
        assert create_b1.status_code == 201
        lead_b1_id = create_b1.json()["lead"]["id"]
        # Cross-workspace isolation: Workspace B creation must NOT detect Workspace A's lead.
        assert create_b1.json()["duplicate_candidates"] == []

        # Sales Rep B runs duplicate preflight in Workspace A -> sees Workspace A match only.
        dup_check_b = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads/duplicate-check",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"email": "ELENA@targetco.com", "phone": "14155550142"},
        )
        assert dup_check_b.status_code == 200
        dup_items_b = dup_check_b.json()
        assert len(dup_items_b) == 1
        assert dup_items_b[0]["accessible"] is False
        assert dup_items_b[0]["id"] is None
        assert dup_items_b[0]["email"] is None
        assert sorted(dup_items_b[0]["matched_on"]) == ["email", "phone"]

        # Sales Rep B creates a second lead in Workspace A using the formatted phone (allowed).
        create_a2 = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_b}"},
            json={
                "full_name": "Marcus Vance",
                "email": "marcus@acme-alpha.io",
                "phone": "14155550142",
                "company_name": "Alpha Labs",
                "source": "referral",
                "status": "working",
            },
        )
        assert create_a2.status_code == 201
        lead_a2 = create_a2.json()["lead"]
        assert lead_a2["assigned_to"] == str(user_b)
        assert len(create_a2.json()["duplicate_candidates"]) == 1
        assert create_a2.json()["duplicate_candidates"][0]["matched_on"] == ["phone"]

        # Owner A creates a third unassigned lead for filter/pagination tests.
        create_a3 = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "full_name": "Zara Chen",
                "email": "zara@beta-sys.com",
                "company_name": "Beta Systems",
                "source": "outbound",
                "status": "qualified",
                "assigned_to": None,
            },
        )
        assert create_a3.status_code == 201
        lead_a3 = create_a3.json()["lead"]
        assert lead_a3["assigned_to"] is None

        # Sales Rep B cannot read Owner A's lead detail or list other reps' leads.
        rep_get_a1 = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a1['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert rep_get_a1.status_code == 403

        rep_list = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert rep_list.status_code == 200
        assert [item["id"] for item in rep_list.json()["items"]] == [lead_a2["id"]]

        # Search, filters, sorting, and pagination on Owner A side.
        search_resp = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?search=TargetCo",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert search_resp.status_code == 200
        assert [item["id"] for item in search_resp.json()["items"]] == [lead_a1["id"]]

        filter_status = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?status=working&source=referral",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert filter_status.status_code == 200
        assert [item["id"] for item in filter_status.json()["items"]] == [lead_a2["id"]]

        filter_unassigned = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?unassigned=true",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert filter_unassigned.status_code == 200
        assert [item["id"] for item in filter_unassigned.json()["items"]] == [lead_a3["id"]]

        page_1 = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?sort_by=full_name&sort_dir=asc&page=1&page_size=2",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert page_1.status_code == 200
        assert page_1.json()["total"] == 3
        assert page_1.json()["total_pages"] == 2
        assert [item["full_name"] for item in page_1.json()["items"]] == [
            "Elena Rostova",
            "Marcus Vance",
        ]

        page_2 = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?sort_by=full_name&sort_dir=asc&page=2&page_size=2",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert page_2.status_code == 200
        assert [item["full_name"] for item in page_2.json()["items"]] == ["Zara Chen"]

        # Valid status transition succeeds; invalid revert fails with 422.
        patch_valid = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a1['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "working", "notes": "Qualified budget call booked"},
        )
        assert patch_valid.status_code == 200
        assert patch_valid.json()["lead"]["status"] == "working"

        patch_invalid = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a1['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "new"},
        )
        assert patch_invalid.status_code == 422
        assert patch_invalid.json()["error"]["code"] == "invalid_status_transition"

        # Assignment: owner can reassign to active member B, but not to non-member C.
        assign_member = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a3['id']}/assign",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"assigned_to": str(user_b)},
        )
        assert assign_member.status_code == 200
        assert assign_member.json()["assigned_to"] == str(user_b)

        assign_non_member = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a3['id']}/assign",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"assigned_to": str(user_c)},
        )
        assert assign_non_member.status_code == 422
        assert assign_non_member.json()["error"]["code"] == "invalid_assignee"

        # Archiving preserves row, hides from default list, excludes duplicates, and blocks edits.
        archive_resp = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a1['id']}/archive",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert archive_resp.status_code == 200
        assert archive_resp.json()["archived_at"] is not None

        default_list = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert default_list.status_code == 200
        assert default_list.json()["total"] == 2

        archived_list = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads?include_archived=true",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert archived_list.status_code == 200
        assert archived_list.json()["total"] == 3

        dup_after_archive = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads/duplicate-check",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"email": "elena@targetco.com"},
        )
        assert dup_after_archive.status_code == 200
        assert dup_after_archive.json() == []

        edit_archived = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_a1['id']}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"company_name": "Frozen"},
        )
        assert edit_archived.status_code == 409

        # Cross-workspace API denial checks.
        outsider_access = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_c}"},
        )
        assert outsider_access.status_code == 403

        cross_ws_record = await client.get(
            f"/api/v1/workspaces/{ws_a}/leads/{lead_b1_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert cross_ws_record.status_code == 404

    # Direct PostgreSQL RLS verification with revdesk_runtime connection pool.
    runtime_session_factory = async_sessionmaker(runtime_engine, expire_on_commit=False)

    async with runtime_session_factory() as session:
        # Missing workspace context returns 0 rows and rejects direct inserts via RLS.
        async with session.begin():
            count_missing = (
                await session.execute(text("SELECT count(*) FROM public.leads"))
            ).scalar_one()
            assert count_missing == 0

        async with session.begin():
            await set_transaction_context(session, user_id=user_a, workspace_id=ws_a)
            ws_a_rows = (
                await session.execute(text("SELECT id, workspace_id FROM public.leads"))
            ).all()
            assert len(ws_a_rows) == 3
            assert all(row.workspace_id == ws_a for row in ws_a_rows)

            # Writing a Workspace B row inside a Workspace A transaction fails RLS WITH CHECK.
            savepoint = await session.begin_nested()
            with pytest.raises(DBAPIError):
                await session.execute(
                    text(
                        "INSERT INTO public.leads (id, workspace_id, full_name, created_by) "
                        "VALUES (:id, :ws_b, 'Forged Cross-Tenant', :u_a)"
                    ),
                    {"id": uuid4(), "ws_b": ws_b, "u_a": user_a},
                )
            await savepoint.rollback()

        # Pooled connection reuse immediately after commit must not leak ws_a context.
        async with session.begin():
            leaked_setting = (
                await session.execute(text("SELECT current_setting('app.workspace_id', true)"))
            ).scalar_one()
            assert leaked_setting in (None, "")
            count_after_pool_reuse = (
                await session.execute(text("SELECT count(*) FROM public.leads"))
            ).scalar_one()
            assert count_after_pool_reuse == 0


async def test_postgres_leads_security_assignments_transitions_and_rep_rbac(
    pg_environment: dict[str, object],
) -> None:
    """Verify real-auth/DB rejections for invalid transitions, inactive assignees, and rep RBAC."""
    admin_engine = pg_environment["admin_engine"]
    runtime_url = pg_environment["runtime_url"]
    user_a = pg_environment["user_a"]
    user_b = pg_environment["user_b"]
    user_c = pg_environment["user_c"]
    assert isinstance(admin_engine, AsyncEngine)
    assert isinstance(runtime_url, str)
    assert isinstance(user_a, UUID)
    assert isinstance(user_b, UUID)
    assert isinstance(user_c, UUID)

    user_suspended = uuid4()
    user_invited = uuid4()
    ws_a = uuid4()
    ws_b = uuid4()
    converted_lead_id = uuid4()

    dispatcher = RecordingDispatcher()

    def auth_admin_handler(request: httpx.Request) -> httpx.Response:
        target_id = request.url.path.rsplit("/", 1)[-1]
        emails = {
            str(user_a): "owner-a@example.com",
            str(user_b): "member-b@example.com",
            str(user_c): "outsider-c@example.com",
            str(user_suspended): "suspended@example.com",
            str(user_invited): "invited@example.com",
        }
        return httpx.Response(
            200,
            json={
                "id": target_id,
                "email": emails[target_id],
                "email_confirmed_at": "2026-12-10T10:00:00Z",
            },
        )

    admin_http = httpx.AsyncClient(transport=httpx.MockTransport(auth_admin_handler))
    email_verifier = SupabaseAdminUserVerifier(
        settings=Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="test",
            supabase_url="https://project.supabase.co",
            supabase_secret_key="sb_secret_test_admin_key",
        ),
        http_client=admin_http,
    )

    token_a = _make_token(user_id=user_a, email="owner-a@example.com", email_verified=True)
    token_b = _make_token(user_id=user_b, email="member-b@example.com", email_verified=True)

    async with admin_engine.begin() as conn:
        for uid, email, display in (
            (user_suspended, "suspended@example.com", "Suspended Rep"),
            (user_invited, "invited@example.com", "Invited User"),
        ):
            await conn.execute(
                text("INSERT INTO auth.users (id, email) VALUES (:id, :email)"),
                {"id": uid, "email": email},
            )
            await conn.execute(
                text(
                    "INSERT INTO public.profiles (id, display_name) VALUES (:id, :name) "
                    "ON CONFLICT (id) DO NOTHING"
                ),
                {"id": uid, "name": display},
            )

        for uid, display in ((user_a, "Owner A"), (user_b, "Rep B"), (user_c, "Owner C")):
            await conn.execute(
                text(
                    "INSERT INTO public.profiles (id, display_name) VALUES (:id, :name) "
                    "ON CONFLICT (id) DO NOTHING"
                ),
                {"id": uid, "name": display},
            )

        await conn.execute(
            text(
                "INSERT INTO public.workspaces (id, name, slug, created_by) "
                "VALUES (:ws_a, 'Workspace A', :slug_a, :u_a), "
                "       (:ws_b, 'Workspace B', :slug_b, :u_c)"
            ),
            {
                "ws_a": ws_a,
                "ws_b": ws_b,
                "slug_a": f"sec-a-{ws_a.hex[:8]}",
                "slug_b": f"sec-b-{ws_b.hex[:8]}",
                "u_a": user_a,
                "u_c": user_c,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO public.workspace_memberships (workspace_id, user_id, role, status) "
                "VALUES (:ws_a, :u_a, 'owner', 'active'), "
                "       (:ws_a, :u_b, 'sales_rep', 'active'), "
                "       (:ws_a, :u_susp, 'sales_rep', 'suspended'), "
                "       (:ws_b, :u_c, 'owner', 'active')"
            ),
            {
                "ws_a": ws_a,
                "ws_b": ws_b,
                "u_a": user_a,
                "u_b": user_b,
                "u_susp": user_suspended,
                "u_c": user_c,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO public.workspace_invitations "
                "(workspace_id, email, role, invited_by, status, expires_at, token_hash) "
                "VALUES (:ws_a, 'invited@example.com', 'sales_rep', :u_a, 'pending', "
                "        :expires_at, :token_hash)"
            ),
            {
                "ws_a": ws_a,
                "u_a": user_a,
                "expires_at": datetime.now(tz=UTC) + timedelta(days=3),
                "token_hash": hash_invitation_token("pending-invite-user-token-001"),
            },
        )
        await conn.execute(
            text(
                "INSERT INTO public.leads "
                "(id, workspace_id, full_name, status, assigned_to, created_by, converted_at) "
                "VALUES (:id, :ws_a, 'Converted Prospect', 'converted', :u_a, :u_a, :converted_at)"
            ),
            {
                "id": converted_lead_id,
                "ws_a": ws_a,
                "u_a": user_a,
                "converted_at": datetime.now(tz=UTC),
            },
        )

    async with admin_http, _build_api_client(runtime_url, dispatcher, email_verifier) as client:
        # 1. Invalid status transitions via HTTP API (without dependency overrides).
        owner_create = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"full_name": "Owner Lead", "status": "new"},
        )
        assert owner_create.status_code == 201
        owner_lead_id = UUID(owner_create.json()["lead"]["id"])

        for bad_status, expected_code in (
            ("unsupported_stage", "validation_error"),
            ("converted", "validation_error"),
        ):
            bad_post = await client.post(
                f"/api/v1/workspaces/{ws_a}/leads",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"full_name": "Rejected Create Lead", "status": bad_status},
            )
            assert bad_post.status_code == 422
            assert bad_post.json()["error"]["code"] == expected_code

        for bad_patch_payload, expected_code in (
            ({"status": "unsupported_stage"}, "validation_error"),
            ({"status": None}, "validation_error"),
            ({"status": "converted"}, "invalid_status_transition"),
        ):
            bad_patch = await client.patch(
                f"/api/v1/workspaces/{ws_a}/leads/{owner_lead_id}",
                headers={"Authorization": f"Bearer {token_a}"},
                json=bad_patch_payload,
            )
            assert bad_patch.status_code == 422
            assert bad_patch.json()["error"]["code"] == expected_code

        move_unqualified = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{owner_lead_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "unqualified"},
        )
        assert move_unqualified.status_code == 200
        assert move_unqualified.json()["lead"]["status"] == "unqualified"

        unqualified_to_qualified = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{owner_lead_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "qualified"},
        )
        assert unqualified_to_qualified.status_code == 422
        assert unqualified_to_qualified.json()["error"]["code"] == "invalid_status_transition"

        edit_converted = await client.patch(
            f"/api/v1/workspaces/{ws_a}/leads/{converted_lead_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"status": "working"},
        )
        assert edit_converted.status_code == 422
        assert edit_converted.json()["error"]["code"] == "lead_already_converted"

        # 2. Invalid assignments: suspended member, invited (pending) user, and cross-ws non-member.
        for target_id, label in (
            (user_suspended, "Suspended Target"),
            (user_invited, "Invited Target"),
            (user_c, "Cross Workspace Target"),
        ):
            bad_post_assign = await client.post(
                f"/api/v1/workspaces/{ws_a}/leads",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"full_name": label, "assigned_to": str(target_id)},
            )
            assert bad_post_assign.status_code == 422
            assert bad_post_assign.json()["error"]["code"] == "invalid_assignee"

            bad_patch_assign = await client.patch(
                f"/api/v1/workspaces/{ws_a}/leads/{owner_lead_id}",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"assigned_to": str(target_id)},
            )
            assert bad_patch_assign.status_code == 422
            assert bad_patch_assign.json()["error"]["code"] == "invalid_assignee"

            bad_endpoint_assign = await client.post(
                f"/api/v1/workspaces/{ws_a}/leads/{owner_lead_id}/assign",
                headers={"Authorization": f"Bearer {token_a}"},
                json={"assigned_to": str(target_id)},
            )
            assert bad_endpoint_assign.status_code == 422
            assert bad_endpoint_assign.json()["error"]["code"] == "invalid_assignee"

        # 3. Sales Rep authorization bypass attempts using real JWT and Postgres (no overrides).
        rep_create_own = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"full_name": "Rep Own Lead"},
        )
        assert rep_create_own.status_code == 201
        rep_lead_id = UUID(rep_create_own.json()["lead"]["id"])
        assert rep_create_own.json()["lead"]["assigned_to"] == str(user_b)

        # Sales rep cannot create a lead assigned to another member.
        rep_create_for_owner = await client.post(
            f"/api/v1/workspaces/{ws_a}/leads",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"full_name": "Unauthorized Rep Delegation", "assigned_to": str(user_a)},
        )
        assert rep_create_for_owner.status_code == 403
        assert rep_create_for_owner.json()["error"]["code"] == "forbidden"

        # Sales rep cannot reassign or unassign own lead or teammate's lead via POST /assign.
        for target_lead_id, payload in (
            (rep_lead_id, {"assigned_to": str(user_a)}),
            (rep_lead_id, {"assigned_to": None}),
            (owner_lead_id, {"assigned_to": str(user_b)}),
        ):
            assign_attempt = await client.post(
                f"/api/v1/workspaces/{ws_a}/leads/{target_lead_id}/assign",
                headers={"Authorization": f"Bearer {token_b}"},
                json=payload,
            )
            assert assign_attempt.status_code == 403
            assert assign_attempt.json()["error"]["code"] == "forbidden"

        # Sales rep cannot bypass /assign via PATCH on own lead or teammate's lead.
        for target_lead_id, payload in (
            (rep_lead_id, {"assigned_to": str(user_a)}),
            (rep_lead_id, {"assigned_to": None}),
            (owner_lead_id, {"assigned_to": str(user_b)}),
        ):
            patch_assign_attempt = await client.patch(
                f"/api/v1/workspaces/{ws_a}/leads/{target_lead_id}",
                headers={"Authorization": f"Bearer {token_b}"},
                json=payload,
            )
            assert patch_assign_attempt.status_code == 403
            assert patch_assign_attempt.json()["error"]["code"] == "forbidden"

    # Verify database rows remained completely unchanged after all rejected requests.
    async with admin_engine.connect() as conn:
        owner_row = (
            await conn.execute(
                text("SELECT status, assigned_to FROM public.leads WHERE id = :id"),
                {"id": owner_lead_id},
            )
        ).one()
        assert owner_row == ("unqualified", user_a)

        converted_row = (
            await conn.execute(
                text("SELECT status FROM public.leads WHERE id = :id"),
                {"id": converted_lead_id},
            )
        ).one()
        assert converted_row[0] == "converted"

        rep_row = (
            await conn.execute(
                text("SELECT assigned_to FROM public.leads WHERE id = :id"),
                {"id": rep_lead_id},
            )
        ).one()
        assert rep_row[0] == user_b

        rejected_rows = (
            await conn.execute(
                text(
                    "SELECT count(*) FROM public.leads "
                    "WHERE workspace_id = :ws_a "
                    "  AND full_name IN ("
                    "    'Rejected Create Lead', 'Suspended Target', 'Invited Target', "
                    "    'Cross Workspace Target', 'Unauthorized Rep Delegation'"
                    "  )"
                ),
                {"ws_a": ws_a},
            )
        ).scalar_one()
        assert rejected_rows == 0
