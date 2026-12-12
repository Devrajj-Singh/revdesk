"""Security helpers, secret redaction, token hashing, and JWT verification."""

import hashlib
import hmac
import secrets
from collections.abc import Mapping
from typing import Any
from uuid import UUID

import jwt
from jwt import InvalidTokenError

from revdesk_api.core.config import Settings
from revdesk_api.core.exceptions import AppError
from revdesk_api.core.redaction import (
    REDACTED_VALUE,
    is_sensitive_key,
    redact_sensitive_mapping,
)
from revdesk_api.integrations.supabase_jwks import JWKSUnavailableError, SupabaseJWKSClient
from revdesk_api.schemas.auth import AuthenticatedPrincipal

__all__ = [
    "REDACTED_VALUE",
    "JwtVerifier",
    "constant_time_equals",
    "generate_invitation_token",
    "hash_invitation_token",
    "is_sensitive_key",
    "redact_sensitive_mapping",
]


def generate_invitation_token() -> tuple[str, str]:
    """Generate a CSPRNG invitation token and its SHA-256 hex digest."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_invitation_token(raw_token)


def hash_invitation_token(raw_token: str) -> str:
    """Hash a raw invitation token using SHA-256."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    """Compare two sensitive strings in constant time."""
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def _extract_email_verified(claims: Mapping[str, Any]) -> bool:
    """Extract email verification status only from server-controlled JWT claims.

    ``user_metadata`` is user-editable via Supabase ``auth.updateUser()`` and must
    never be trusted for security or authorization decisions. Standard Supabase Auth
    JWTs do not include a top-level ``email_verified`` claim by default unless added
    by a Custom Access Token Hook; missing claims therefore fail closed (``False``),
    and privileged operations (such as invitation acceptance) verify ``email_confirmed_at``
    directly against the Supabase Auth Admin API.
    """
    top_level = claims.get("email_verified")
    if isinstance(top_level, bool):
        return top_level

    app_meta = claims.get("app_metadata")
    if isinstance(app_meta, Mapping) and isinstance(app_meta.get("email_verified"), bool):
        return bool(app_meta["email_verified"])

    return False


class JwtVerifier:
    """Verifies Supabase Auth access JWTs using JWKS or explicitly configured HS256."""

    def __init__(self, settings: Settings, jwks_client: SupabaseJWKSClient | None = None) -> None:
        self._settings = settings
        self._jwks_client = jwks_client

    async def verify_token(self, token: str) -> AuthenticatedPrincipal:
        """Verify JWT signature, issuer, audience, expiry, and subject UUID."""
        if not token or not token.strip():
            raise AppError(
                code="unauthenticated",
                message="Authentication required",
                status_code=401,
            )

        try:
            header = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise AppError(
                code="unauthenticated",
                message="Invalid or expired authentication token",
                status_code=401,
            ) from exc

        alg = header.get("alg")
        if not isinstance(alg, str) or alg not in self._settings.allowed_jwt_algorithms:
            raise AppError(
                code="unauthenticated",
                message="Unsupported authentication token algorithm",
                status_code=401,
            )

        expected_issuer = self._settings.resolved_jwt_issuer
        if not expected_issuer:
            raise AppError(
                code="auth_verification_unavailable",
                message="Authentication verification service is unavailable",
                status_code=503,
            )

        claims = await self._decode_verified_claims(
            token=token,
            alg=alg,
            kid=header.get("kid"),
            expected_issuer=expected_issuer,
        )

        sub_raw = claims.get("sub")
        if not isinstance(sub_raw, str):
            raise AppError(
                code="unauthenticated",
                message="Invalid authentication token subject",
                status_code=401,
            )
        try:
            user_id = UUID(sub_raw)
        except ValueError as exc:
            raise AppError(
                code="unauthenticated",
                message="Invalid authentication token subject",
                status_code=401,
            ) from exc

        email_raw = claims.get("email")
        normalized_email = (
            email_raw.strip().lower() if isinstance(email_raw, str) and email_raw.strip() else None
        )
        is_anonymous = claims.get("is_anonymous") is True
        email_verified = False if is_anonymous else _extract_email_verified(claims)

        session_id = claims.get("session_id")
        aal = claims.get("aal")

        return AuthenticatedPrincipal(
            user_id=user_id,
            email=normalized_email,
            email_verified=email_verified,
            session_id=session_id if isinstance(session_id, str) else None,
            aal=aal if isinstance(aal, str) else None,
            claims=claims,
        )

    async def _decode_verified_claims(
        self,
        *,
        token: str,
        alg: str,
        kid: object,
        expected_issuer: str,
    ) -> dict[str, Any]:
        if alg == "HS256":
            if not self._settings.hs256_enabled or self._settings.supabase_jwt_secret is None:
                raise AppError(
                    code="auth_verification_unavailable",
                    message="Authentication verification service is unavailable",
                    status_code=503,
                )
            key: Any = self._settings.supabase_jwt_secret.get_secret_value()
        else:
            if not isinstance(kid, str) or not kid.strip():
                raise AppError(
                    code="unauthenticated",
                    message="Invalid or expired authentication token",
                    status_code=401,
                )
            if self._jwks_client is None:
                raise AppError(
                    code="auth_verification_unavailable",
                    message="Authentication verification service is unavailable",
                    status_code=503,
                )
            try:
                signing_key = await self._jwks_client.get_signing_key(kid)
            except JWKSUnavailableError as exc:
                raise AppError(
                    code="auth_verification_unavailable",
                    message="Authentication verification service is unavailable",
                    status_code=503,
                ) from exc

            if signing_key is None:
                raise AppError(
                    code="unauthenticated",
                    message="Invalid or expired authentication token",
                    status_code=401,
                )
            jwk_alg = signing_key.algorithm_name
            if jwk_alg and jwk_alg != alg:
                raise AppError(
                    code="unauthenticated",
                    message="Invalid or expired authentication token",
                    status_code=401,
                )
            key = signing_key.key

        try:
            decoded: dict[str, Any] = jwt.decode(
                token,
                key=key,
                algorithms=[alg],
                audience=self._settings.supabase_jwt_audience,
                issuer=expected_issuer,
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                    "require": ["exp", "sub", "iss", "aud"],
                },
            )
        except InvalidTokenError as exc:
            raise AppError(
                code="unauthenticated",
                message="Invalid or expired authentication token",
                status_code=401,
            ) from exc

        return decoded
