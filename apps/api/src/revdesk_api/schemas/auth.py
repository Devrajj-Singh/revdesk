"""Authentication principal schema resolved from verified JWT claims."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AuthenticatedPrincipal(BaseModel):
    """Typed identity for an authenticated Supabase Auth user.

    Workspace roles and membership status are never read from JWT claims; they
    are resolved exclusively from PostgreSQL workspace membership records.
    """

    user_id: UUID
    email: str | None = None
    email_verified: bool = False
    session_id: str | None = None
    aal: str | None = None
    claims: dict[str, Any] = Field(default_factory=dict)
