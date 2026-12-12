"""Workspace-scoped PostgreSQL repository for CRM leads."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from revdesk_api.core.leads import LeadSortField, LeadSource, LeadStatus, SortDirection
from revdesk_api.models.lead import Lead
from revdesk_api.models.membership import WorkspaceMembership
from revdesk_api.models.profile import Profile


def _escape_ilike(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


_SORT_COLUMNS = {
    LeadSortField.CREATED_AT: Lead.created_at,
    LeadSortField.UPDATED_AT: Lead.updated_at,
    LeadSortField.FULL_NAME: Lead.full_name,
    LeadSortField.COMPANY_NAME: Lead.company_name,
    LeadSortField.STATUS: Lead.status,
    LeadSortField.SOURCE: Lead.source,
}


@dataclass(frozen=True, slots=True)
class LeadRowWithAssignee:
    """Lead row paired with its optional assignee display name."""

    lead: Lead
    assignee_display_name: str | None


class LeadRepository:
    """Data access for public.leads under active workspace RLS context."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        workspace_id: UUID,
        first_name: str | None,
        last_name: str | None,
        full_name: str,
        email: str | None,
        phone: str | None,
        phone_normalized: str | None,
        company_name: str | None,
        job_title: str | None,
        source: str,
        status: str,
        notes: str | None,
        assigned_to: UUID | None,
        created_by: UUID,
    ) -> Lead:
        lead = Lead(
            workspace_id=workspace_id,
            first_name=first_name,
            last_name=last_name,
            full_name=full_name,
            email=email,
            phone=phone,
            phone_normalized=phone_normalized,
            company_name=company_name,
            job_title=job_title,
            source=source,
            status=status,
            notes=notes,
            assigned_to=assigned_to,
            created_by=created_by,
        )
        self._session.add(lead)
        await self._session.flush()
        return lead

    async def get_by_id(
        self,
        *,
        workspace_id: UUID,
        lead_id: UUID,
        for_update: bool = False,
    ) -> Lead | None:
        stmt = select(Lead).where(
            Lead.workspace_id == workspace_id,
            Lead.id == lead_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_assignee_display_name(self, user_id: UUID | None) -> str | None:
        if user_id is None:
            return None
        stmt = select(Profile.display_name).where(Profile.id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def is_active_workspace_member(
        self,
        *,
        workspace_id: UUID,
        user_id: UUID,
    ) -> bool:
        stmt = select(WorkspaceMembership.id).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user_id,
            WorkspaceMembership.status == "active",
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_leads(
        self,
        *,
        workspace_id: UUID,
        scoped_user_id: UUID | None,
        search: str | None,
        status: LeadStatus | None,
        source: LeadSource | None,
        assigned_to: UUID | None,
        unassigned: bool,
        created_from: datetime | None,
        created_to: datetime | None,
        include_archived: bool,
        sort_by: LeadSortField,
        sort_dir: SortDirection,
        page: int,
        page_size: int,
    ) -> tuple[list[LeadRowWithAssignee], int]:
        conditions: list[ColumnElement[bool]] = [Lead.workspace_id == workspace_id]

        if scoped_user_id is not None:
            conditions.append(
                or_(Lead.assigned_to == scoped_user_id, Lead.created_by == scoped_user_id)
            )

        if not include_archived:
            conditions.append(Lead.archived_at.is_(None))

        if status is not None:
            conditions.append(Lead.status == status.value)

        if source is not None:
            conditions.append(Lead.source == source.value)

        if unassigned:
            conditions.append(Lead.assigned_to.is_(None))
        elif assigned_to is not None:
            conditions.append(Lead.assigned_to == assigned_to)

        if created_from is not None:
            conditions.append(Lead.created_at >= created_from)

        if created_to is not None:
            conditions.append(Lead.created_at <= created_to)

        if search:
            pattern = f"%{_escape_ilike(search)}%"
            conditions.append(
                or_(
                    Lead.full_name.ilike(pattern, escape="\\"),
                    Lead.email.ilike(pattern, escape="\\"),
                    Lead.phone.ilike(pattern, escape="\\"),
                    Lead.company_name.ilike(pattern, escape="\\"),
                    Lead.job_title.ilike(pattern, escape="\\"),
                )
            )

        count_stmt = select(func.count()).select_from(Lead).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        if total == 0:
            return [], 0

        sort_column = _SORT_COLUMNS[sort_by]
        order_expr = sort_column.asc() if sort_dir == SortDirection.ASC else sort_column.desc()

        assignee_profile = aliased(Profile)
        data_stmt = (
            select(Lead, assignee_profile.display_name)
            .outerjoin(assignee_profile, assignee_profile.id == Lead.assigned_to)
            .where(*conditions)
            .order_by(order_expr, Lead.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(data_stmt)).all()
        return [
            LeadRowWithAssignee(lead=row[0], assignee_display_name=row[1]) for row in rows
        ], total

    async def find_duplicate_candidates(
        self,
        *,
        workspace_id: UUID,
        normalized_email: str | None,
        phone_normalized: str | None,
        exclude_lead_id: UUID | None = None,
        limit: int = 10,
    ) -> list[Lead]:
        match_clauses: list[ColumnElement[bool]] = []
        if normalized_email is not None:
            match_clauses.append(func.lower(Lead.email) == normalized_email)
        if phone_normalized is not None:
            match_clauses.append(Lead.phone_normalized == phone_normalized)

        if not match_clauses:
            return []

        conditions: list[ColumnElement[bool]] = [
            Lead.workspace_id == workspace_id,
            Lead.archived_at.is_(None),
            or_(*match_clauses),
        ]
        if exclude_lead_id is not None:
            conditions.append(Lead.id != exclude_lead_id)

        stmt = (
            select(Lead)
            .where(*conditions)
            .order_by(Lead.created_at.desc(), Lead.id.asc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
