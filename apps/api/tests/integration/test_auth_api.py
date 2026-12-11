"""Integration tests for FastAPI authentication enforcement."""

import time
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from revdesk_api.core.config import Settings
from revdesk_api.main import create_app


def _hs256_app(secret: str = "test-hs256-jwt-secret-32-bytes-long") -> tuple[TestClient, str]:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="test",
        supabase_url="https://project.supabase.co",
        supabase_jwt_algorithms="HS256",
        supabase_jwt_secret=secret,
    )
    return TestClient(create_app(settings)), secret


def test_protected_endpoints_reject_missing_and_malformed_tokens() -> None:
    """Missing, non-bearer, and invalid tokens return 401 error envelopes."""
    client, secret = _hs256_app()

    for path in ("/api/v1/me", "/api/v1/workspaces"):
        no_auth = client.get(path)
        assert no_auth.status_code == 401
        assert no_auth.json()["error"]["code"] == "unauthenticated"

        bad_scheme = client.get(path, headers={"Authorization": "Basic dXNlcjpwYXNz"})
        assert bad_scheme.status_code == 401

        malformed = client.get(path, headers={"Authorization": "Bearer not.a.jwt"})
        assert malformed.status_code == 401

        wrong_sig = jwt.encode(
            {
                "sub": str(uuid4()),
                "iss": "https://project.supabase.co/auth/v1",
                "aud": "authenticated",
                "exp": int(time.time()) + 300,
            },
            "wrong-secret-32-bytes-long-0000000",
            algorithm="HS256",
        )
        invalid_resp = client.get(path, headers={"Authorization": f"Bearer {wrong_sig}"})
        assert invalid_resp.status_code == 401
        assert secret not in invalid_resp.text
