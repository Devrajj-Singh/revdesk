"""SQLAlchemy ORM model for public.workspaces."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CHAR, CheckConstraint, DateTime, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from revdesk_api.db.base import Base


class Workspace(Base):
    """Tenant organization workspace."""

    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("length(trim(name)) between 2 and 120", name="workspaces_name_length"),
        CheckConstraint(
            "slug ~ '^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$'", name="workspaces_slug_format"
        ),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    default_currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD")
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
