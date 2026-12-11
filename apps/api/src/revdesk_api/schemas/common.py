"""Shared API schemas such as standard error envelopes."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured detail for a field or validation error."""

    field: str | None = None
    message: str
    type: str | None = None


class ErrorBody(BaseModel):
    """Inner error payload following docs/06-api-contract.md."""

    code: str
    message: str
    request_id: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Top-level error envelope."""

    error: ErrorBody
