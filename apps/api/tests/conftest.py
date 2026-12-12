"""Shared pytest fixtures for RevDesk API tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from revdesk_api.core.config import Settings
from revdesk_api.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings without external credentials."""
    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="test",
        web_origin="http://localhost:3000",
        trusted_hosts="localhost,127.0.0.1",
        log_level="INFO",
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Return a FastAPI TestClient configured for M0 tests."""
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
