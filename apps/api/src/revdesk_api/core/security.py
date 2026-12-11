"""Foundational security helpers for M0.

JWT signature verification, Supabase JWKS integration, and workspace authorization
dependencies are intentionally deferred to Milestone M1.
"""

from collections.abc import Mapping
from typing import Any

REDACTED_VALUE = "[REDACTED]"

_SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "password",
        "secret",
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "x-api-key",
        "supabase_secret_key",
        "database_url",
        "ai_api_key",
    }
)


def is_sensitive_key(key: str) -> bool:
    """Return True if a field name represents a credential or secret."""
    normalized = key.strip().lower()
    if normalized in _SENSITIVE_KEYS:
        return True
    return normalized.endswith(("_secret", "_token", "_password", "_api_key"))


def redact_sensitive_mapping(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return a shallow-redacted copy of a mapping safe for structured logs."""
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        if is_sensitive_key(key):
            sanitized[key] = REDACTED_VALUE
        elif isinstance(value, Mapping):
            sanitized[key] = redact_sensitive_mapping(value)
        else:
            sanitized[key] = value
    return sanitized
