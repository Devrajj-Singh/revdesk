"""SQLAlchemy ORM model for public.leads."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from revdesk_api.db.base import Base


class Lead(Base):
    """Workspace-scoped CRM lead record."""

    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_leads_workspace_id_id"),
        ForeignKeyConstraint(
            ["workspace_id", "assigned_to"],
            ["public.workspace_memberships.workspace_id", "public.workspace_memberships.user_id"],
            deferrable=True,
            initially="DEFERRED",
            name="leads_workspace_id_assigned_to_fkey",
        ),
        CheckConstraint(
            "status in ('new', 'working', 'qualified', 'unqualified', 'converted')",
            name="leads_status_check",
        ),
        CheckConstraint(
            "(status = 'converted' and converted_at is not null) "
            "or (status <> 'converted' and converted_at is null)",
            name="leads_converted_at_check",
        ),
        CheckConstraint(
            "length(trim(full_name)) between 1 and 200", name="ck_leads_full_name_length"
        ),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("public.workspaces.id", ondelete="cascade"),
        nullable=False,
    )
    first_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_normalized: Mapped[str | None] = mapped_column(Text, nullable=True)
    company_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_to: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    converted_contact_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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
