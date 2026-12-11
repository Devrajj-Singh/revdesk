"""Security baseline tests for M0 HTTP headers and trusted host enforcement."""

from fastapi.testclient import TestClient

from revdesk_api.core.config import Settings
from revdesk_api.main import create_app


def test_security_response_headers_are_present(client: TestClient) -> None:
    """Responses include baseline defensive HTTP headers."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_untrusted_host_header_is_rejected() -> None:
    """Requests with an unrecognized Host header are rejected by TrustedHostMiddleware."""
    app = create_app(
        Settings(_env_file=None, app_env="production", trusted_hosts="api.revdesk.example")  # type: ignore[call-arg]
    )
    client = TestClient(app)
    response = client.get("/health", headers={"Host": "evil.example.test"})
    assert response.status_code == 400
