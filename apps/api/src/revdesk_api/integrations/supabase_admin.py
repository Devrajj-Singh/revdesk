"""Server-side Supabase Auth Admin API client for teammate invitation dispatch."""

from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from revdesk_api.core.config import Settings


class InvitationDeliveryError(Exception):
    """Raised when Supabase Auth invitation delivery fails."""


@dataclass(frozen=True, slots=True)
class InvitationDispatchResult:
    """Outcome of attempting to dispatch a teammate invitation via Supabase Auth."""

    email_sent: bool
    delivery_status: Literal["sent", "existing_user_sign_in_required", "not_configured"]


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
        supabase_url = self._settings.supabase_url
        secret_key = self._settings.supabase_secret_key

        if (
            not supabase_url
            or secret_key is None
            or not secret_key.get_secret_value()
            or secret_key.get_secret_value() == "SET_ONLY_IF_A_SERVER_ADMIN_OPERATION_REQUIRES_IT"
        ):
            if self._settings.app_env in {"staging", "production"}:
                raise InvitationDeliveryError(
                    "Supabase admin credentials are required for invitation delivery"
                )
            return InvitationDispatchResult(email_sent=False, delivery_status="not_configured")

        token = secret_key.get_secret_value()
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
