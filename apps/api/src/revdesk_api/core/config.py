"""Application configuration and environment validation."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _validate_http_url(value: str, field_name: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        msg = f"{field_name} must be a valid http:// or https:// URL"
        raise ValueError(msg)
    return value.rstrip("/")


class Settings(BaseSettings):
    """Validated RevDesk API settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "RevDesk API"
    api_v1_prefix: str = "/api/v1"
    web_origin: str = "http://localhost:3000"

    # Optional in M0; required when M1 auth/database milestones are implemented.
    supabase_url: str | None = None
    supabase_jwks_url: str | None = None
    supabase_secret_key: SecretStr | None = None
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None

    # Optional until M5 AI assistance milestone.
    ai_provider: str = "openai_compatible"
    ai_base_url: str | None = None
    ai_api_key: SecretStr | None = None
    ai_model: str | None = None
    ai_timeout_seconds: int = Field(default=30, gt=0, le=300)
    ai_max_output_tokens: int = Field(default=700, gt=0, le=16384)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    trusted_hosts: str = "localhost,127.0.0.1"
    rate_limit_redis_prefix: str = "revdesk:ratelimit:"

    @field_validator("app_env", mode="before")
    @classmethod
    def normalize_app_env(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_v1_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            msg = "API_V1_PREFIX must start with '/'"
            raise ValueError(msg)
        if len(cleaned) > 1:
            cleaned = cleaned.rstrip("/")
        return cleaned

    @field_validator("web_origin")
    @classmethod
    def validate_web_origin(cls, value: str) -> str:
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if not origins:
            msg = "WEB_ORIGIN must contain at least one origin"
            raise ValueError(msg)
        normalized = [_validate_http_url(origin, "WEB_ORIGIN") for origin in origins]
        return ",".join(normalized)

    @field_validator("trusted_hosts")
    @classmethod
    def validate_trusted_hosts(cls, value: str) -> str:
        hosts = [item.strip() for item in value.split(",") if item.strip()]
        if not hosts:
            msg = "TRUSTED_HOSTS must contain at least one host"
            raise ValueError(msg)
        return ",".join(hosts)

    @field_validator("supabase_url", "supabase_jwks_url", "ai_base_url", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("supabase_url", "supabase_jwks_url", "ai_base_url")
    @classmethod
    def validate_optional_urls(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_http_url(value, "URL setting")

    @property
    def cors_origins(self) -> list[str]:
        """Return configured CORS origins as a list."""
        return [item.strip() for item in self.web_origin.split(",") if item.strip()]

    @property
    def trusted_hosts_list(self) -> list[str]:
        """Return configured trusted hosts, allowing TestClient in test mode."""
        hosts = [item.strip() for item in self.trusted_hosts.split(",") if item.strip()]
        if self.app_env == "test" and "testserver" not in hosts:
            hosts.append("testserver")
        return hosts

    @property
    def docs_enabled(self) -> bool:
        """Enable interactive OpenAPI docs only in local development and tests."""
        return self.app_env in {"development", "test"}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
