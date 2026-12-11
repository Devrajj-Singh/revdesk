"""FastAPI authentication dependency resolving the verified JWT principal."""

from functools import lru_cache

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from revdesk_api.core.config import Settings, get_settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.security import JwtVerifier
from revdesk_api.integrations.supabase_jwks import SupabaseJWKSClient
from revdesk_api.schemas.auth import AuthenticatedPrincipal

_bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=8)
def _cached_jwks_client(
    jwks_url: str,
    cache_ttl_seconds: int,
    refresh_cooldown_seconds: int,
    timeout_seconds: float,
) -> SupabaseJWKSClient:
    return SupabaseJWKSClient(
        jwks_url=jwks_url,
        cache_ttl_seconds=cache_ttl_seconds,
        refresh_cooldown_seconds=refresh_cooldown_seconds,
        timeout_seconds=timeout_seconds,
    )


def get_jwt_verifier(settings: Settings = Depends(get_settings)) -> JwtVerifier:
    """Construct a JwtVerifier configured from application settings."""
    jwks_client: SupabaseJWKSClient | None = None
    if settings.resolved_jwks_url:
        jwks_client = _cached_jwks_client(
            settings.resolved_jwks_url,
            settings.jwks_cache_ttl_seconds,
            settings.jwks_refresh_cooldown_seconds,
            settings.jwks_timeout_seconds,
        )
    return JwtVerifier(settings=settings, jwks_client=jwks_client)


async def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    verifier: JwtVerifier = Depends(get_jwt_verifier),
) -> AuthenticatedPrincipal:
    """Validate Authorization Bearer token and attach principal to request state."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(
            code="unauthenticated",
            message="Authentication required",
            status_code=401,
        )

    principal = await verifier.verify_token(credentials.credentials)
    request.state.user_id = str(principal.user_id)
    return principal
