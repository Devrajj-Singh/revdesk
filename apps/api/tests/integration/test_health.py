"""Integration tests for M0 health, readiness, CORS, and error envelopes."""

from fastapi.testclient import TestClient

from revdesk_api.core.config import Settings
from revdesk_api.main import create_app


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    """GET /health returns 200 without external DB dependencies."""
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "RevDesk API"
    assert body["environment"] == "test"
    assert "X-Request-ID" in response.headers


def test_ready_endpoint_accurately_reports_unconfigured_dependencies(client: TestClient) -> None:
    """GET /ready reports unavailable when DB and auth verification are unconfigured."""
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["configuration"]["status"] == "ok"
    assert body["checks"]["database"]["status"] == "unavailable"
    assert body["checks"]["auth"]["status"] == "unavailable"


def test_api_v1_health_endpoint_returns_ok(client: TestClient) -> None:
    """GET /api/v1/health confirms the versioned router is mounted."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["api_version"] == "v1"


def test_not_found_uses_standard_error_envelope(client: TestClient) -> None:
    """Missing routes return the consistent RevDesk error envelope."""
    response = client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "req-m0-123"})
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"] == "req-m0-123"
    assert body["error"]["details"] == []
    assert response.headers["X-Request-ID"] == "req-m0-123"


def test_cors_allows_configured_web_origin(client: TestClient) -> None:
    """CORS preflight allows WEB_ORIGIN and rejects untrusted origins."""
    allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    disallowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://untrusted.example.test",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers


def test_openapi_docs_enabled_in_development_and_disabled_in_production() -> None:
    """Interactive OpenAPI docs are available in dev/test and disabled in production."""
    dev_client = TestClient(create_app(Settings(_env_file=None, app_env="development")))  # type: ignore[call-arg]
    assert dev_client.get("/openapi.json", headers={"Host": "localhost"}).status_code == 200

    prod_client = TestClient(create_app(Settings(_env_file=None, app_env="production")))  # type: ignore[call-arg]
    assert prod_client.get("/openapi.json", headers={"Host": "localhost"}).status_code == 404
