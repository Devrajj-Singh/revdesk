"""Server-side Supabase Auth Admin API integrations for invites and user verification."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

import httpx

from revdesk_api.core.config import Settings

_EXAMPLE_ADMIN_KEY_PLACEHOLDER = "SET_ONLY_IF_A_SERVER_ADMIN_OPERATION_REQUIRES_IT"


class InvitationDeliveryError(Exception):
    """Raised when Supabase Auth invitation delivery fails."""


class EmailVerificationUnavailableError(Exception):
    """Raised when authoritative Supabase Auth Admin verification is unavailable."""


@dataclass(frozen=True, slots=True)
class InvitationDispatchResult:
    """Outcome of attempting to dispatch a teammate invitation via Supabase Auth."""

    email_sent: bool
    delivery_status: Literal["sent", "existing_user_sign_in_required", "not_configured"]


@dataclass(frozen=True, slots=True)
class AuthoritativeEmailStatus:
    """Authoritative email verification state resolved from Supabase Auth Admin API."""

    user_id: UUID
    email: str | None
    email_verified: bool
    email_confirmed_at: datetime | None
    identity_mismatch: bool = False


class InvitationDispatcher(Protocol):
    """Abstract dispatcher allowing tests to mock Supabase Auth email delivery."""

    async def send_invitation(
        self,
        *,
        email: str,
        redirect_to: str,
        workspace_name: str,
    ) -> InvitationDispatchResult:
        """Send an invitation email or report why it could not be dispatched."""


class EmailVerificationChecker(Protocol):
    """Authoritative user email verification checker backed by Supabase Auth Admin API."""

    async def verify_user_email(
        self,
        *,
        user_id: UUID,
        expected_email: str | None,
    ) -> AuthoritativeEmailStatus:
        """Fetch user confirmation status from an authoritative server-side source."""


def _resolve_admin_credentials(settings: Settings) -> tuple[str, str] | None:
    secret = settings.supabase_secret_key
    if not settings.supabase_url or secret is None:
        return None
    secret_value = secret.get_secret_value().strip()
    if not secret_value or secret_value == _EXAMPLE_ADMIN_KEY_PLACEHOLDER:
        return None
    return settings.supabase_url, secret_value


def _parse_optional_iso_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


class SupabaseInvitationDispatcher:
    """Dispatches Auth invitations via Supabase Admin REST API using server-only secrets."""

    def __init__(
        self,
        *,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    async def send_invitation(
        self,
        *,
        email: str,
        redirect_to: str,
        workspace_name: str,
    ) -> InvitationDispatchResult:
        creds = _resolve_admin_credentials(self._settings)
        if creds is None:
            if self._settings.app_env in {"staging", "production"}:
                raise InvitationDeliveryError(
                    "Supabase admin credentials are required for invitation delivery"
                )
            return InvitationDispatchResult(email_sent=False, delivery_status="not_configured")

        supabase_url, token = creds
        endpoint = f"{supabase_url}/auth/v1/invite"
        headers = {
            "Authorization": f"Bearer {token}",
            "apikey": token,
            "Content-Type": "application/json",
        }
        payload = {
            "email": email,
            "redirect_to": redirect_to,
            "data": {
                "invited_workspace_name": workspace_name,
            },
        }

        try:
            if self._http_client is not None:
                response = await self._http_client.post(
                    endpoint,
                    headers=headers,
                    json=payload,
                    timeout=10.0,
                )
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(endpoint, headers=headers, json=payload)
        except Exception as exc:
            raise InvitationDeliveryError("Failed to contact Supabase Auth invite API") from exc

        if response.status_code in {200, 201}:
            return InvitationDispatchResult(email_sent=True, delivery_status="sent")

        if response.status_code == 422:
            body_text = response.text.lower()
            if "already" in body_text or "exists" in body_text:
                return InvitationDispatchResult(
                    email_sent=False,
                    delivery_status="existing_user_sign_in_required",
                )

        raise InvitationDeliveryError(
            f"Supabase Auth invite API rejected request with status {response.status_code}"
        )


class SupabaseAdminUserVerifier:
    """Retrieves authoritative user confirmation status via Supabase Auth Admin API."""

    def __init__(
        self,
        *,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    async def verify_user_email(
        self,
        *,
        user_id: UUID,
        expected_email: str | None,
    ) -> AuthoritativeEmailStatus:
        """Query GET /auth/v1/admin/users/{user_id} and validate id, email, and confirmation."""
        creds = _resolve_admin_credentials(self._settings)
        if creds is None:
            raise EmailVerificationUnavailableError(
                "Supabase admin credentials are not configured for authoritative email verification"
            )

        supabase_url, token = creds
        endpoint = f"{supabase_url}/auth/v1/admin/users/{user_id}"
        headers = {
            "Authorization": f"Bearer {token}",
            "apikey": token,
            "Accept": "application/json",
        }

        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    endpoint,
                    headers=headers,
                    timeout=10.0,
                )
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.get(endpoint, headers=headers)
        except Exception as exc:
            raise EmailVerificationUnavailableError(
                "Failed to contact Supabase Auth Admin API"
            ) from exc

        if response.status_code != 200:
            raise EmailVerificationUnavailableError(
                f"Supabase Auth Admin API returned status {response.status_code}"
            )

        try:
            data = response.json()
        except Exception as exc:
            raise EmailVerificationUnavailableError(
                "Supabase Auth Admin API returned invalid JSON"
            ) from exc

        if not isinstance(data, dict):
            raise EmailVerificationUnavailableError(
                "Supabase Auth Admin API returned an unexpected payload"
            )

        raw_id = data.get("id")
        if not isinstance(raw_id, str):
            raise EmailVerificationUnavailableError(
                "Supabase Auth Admin API response omitted user id"
            )
        try:
            returned_id = UUID(raw_id)
        except ValueError as exc:
            raise EmailVerificationUnavailableError(
                "Supabase Auth Admin API response contained an invalid user id"
            ) from exc

        raw_email = data.get("email")
        normalized_returned_email = (
            raw_email.strip().lower() if isinstance(raw_email, str) and raw_email.strip() else None
        )
        normalized_expected_email = (
            expected_email.strip().lower()
            if isinstance(expected_email, str) and expected_email.strip()
            else None
        )

        if returned_id != user_id:
            return AuthoritativeEmailStatus(
                user_id=returned_id,
                email=normalized_returned_email,
                email_verified=False,
                email_confirmed_at=None,
                identity_mismatch=True,
            )

        if (
            normalized_expected_email is None
            or normalized_returned_email is None
            or normalized_returned_email != normalized_expected_email
        ):
            return AuthoritativeEmailStatus(
                user_id=returned_id,
                email=normalized_returned_email,
                email_verified=False,
                email_confirmed_at=None,
                identity_mismatch=True,
            )

        raw_confirmed = data.get("email_confirmed_at")
        confirmed_at = _parse_optional_iso_datetime(raw_confirmed)
        if raw_confirmed is not None and confirmed_at is None:
            raise EmailVerificationUnavailableError(
                "Supabase Auth Admin API returned an invalid email_confirmed_at timestamp"
            )

        return AuthoritativeEmailStatus(
            user_id=returned_id,
            email=normalized_returned_email,
            email_verified=confirmed_at is not None,
            email_confirmed_at=confirmed_at,
            identity_mismatch=False,
        )
