"""Unit tests for configuration validation and structured logging redaction."""

import pytest
from pydantic import ValidationError

from revdesk_api.core.config import Settings
from revdesk_api.core.security import REDACTED_VALUE, redact_sensitive_mapping


def test_settings_start_without_external_credentials() -> None:
    """M0 API settings load cleanly without real Supabase, DB, or AI keys."""
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.app_env == "development"
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.cors_origins == ["http://localhost:3000"]
    assert settings.supabase_url is None
    assert settings.database_url is None
    assert settings.docs_enabled is True


def test_settings_reject_invalid_web_origin() -> None:
    """Invalid CORS origins fail configuration validation."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, web_origin="localhost:3000")  # type: ignore[call-arg]


def test_settings_reject_invalid_api_prefix() -> None:
    """API_V1_PREFIX must begin with a leading slash."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_v1_prefix="api/v1")  # type: ignore[call-arg]


def test_settings_disable_docs_in_production() -> None:
    """OpenAPI docs are disabled when APP_ENV is production."""
    settings = Settings(_env_file=None, app_env="production")  # type: ignore[call-arg]
    assert settings.docs_enabled is False


def test_redact_sensitive_mapping_masks_secrets() -> None:
    """Sensitive keys are masked while safe operational fields remain intact."""
    payload = {
        "method": "GET",
        "path": "/health",
        "authorization": "Bearer secret-jwt",
        "supabase_secret_key": "super-secret",
        "nested": {"api_key": "sk-test", "status": "ok"},
    }
    redacted = redact_sensitive_mapping(payload)
    assert redacted["method"] == "GET"
    assert redacted["path"] == "/health"
    assert redacted["authorization"] == REDACTED_VALUE
    assert redacted["supabase_secret_key"] == REDACTED_VALUE
    assert redacted["nested"] == {"api_key": REDACTED_VALUE, "status": "ok"}
