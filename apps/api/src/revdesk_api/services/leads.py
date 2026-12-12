"""Transactional domain service for workspace-scoped Lead CRUD, assignment, and duplicates."""

import math
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from revdesk_api.core.exceptions import AppError
from revdesk_api.core.leads import (
    LeadSortField,
    LeadSource,
    LeadStatus,
    SortDirection,
    normalize_lead_email,
    normalize_lead_phone,
    resolve_lead_names,
    validate_lead_status_transition,
)
from revdesk_api.core.permissions import (
    Permission,
    can_access_record,
    has_permission,
    require_permission,
)
from revdesk_api.db.session import set_transaction_context
from revdesk_api.dependencies.workspace import WorkspaceContext
from revdesk_api.models.lead import Lead
from revdesk_api.repositories.leads import LeadRepository
from revdesk_api.schemas.leads import (
    LeadAssignRequest,
    LeadCreateRequest,
    LeadDetailResponse,
    LeadDuplicateCandidate,
    LeadDuplicateCheckRequest,
    LeadListResponse,
    LeadMutationResponse,
    LeadResponse,
    LeadUpdateRequest,
)


def _to_lead_response(lead: Lead, *, assignee_display_name: str | None = None) -> LeadResponse:
    return LeadResponse(
        id=lead.id,
        workspace_id=lead.workspace_id,
        first_name=lead.first_name,
        last_name=lead.last_name,
        full_name=lead.full_name,
        email=lead.email,
        phone=lead.phone,
        company_name=lead.company_name,
        job_title=lead.job_title,
        source=LeadSource(lead.source),
        status=LeadStatus(lead.status),
        notes=lead.notes,
        assigned_to=lead.assigned_to,
        assigned_to_display_name=assignee_display_name,
        created_by=lead.created_by,
        converted_contact_id=lead.converted_contact_id,
        converted_at=lead.converted_at,
        archived_at=lead.archived_at,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
    )


def _to_duplicate_candidate(
    candidate: Lead,
    *,
    target_email: str | None,
    target_phone_norm: str | None,
    context: WorkspaceContext,
) -> LeadDuplicateCandidate:
    matched_on: list[Literal["email", "phone"]] = []
    if (
        target_email is not None
        and candidate.email is not None
        and candidate.email.lower() == target_email
    ):
        matched_on.append("email")
    if (
        target_phone_norm is not None
        and candidate.phone_normalized is not None
        and candidate.phone_normalized == target_phone_norm
    ):
        matched_on.append("phone")

    accessible = can_access_record(
        role=context.role,
        actor_user_id=context.principal.user_id,
        owner_user_id=candidate.assigned_to,
        created_by=candidate.created_by,
        write=False,
    )
    if not accessible:
        return LeadDuplicateCandidate(
            id=None,
            full_name="Existing workspace lead (owned by teammate)",
            company_name=None,
            email=None,
            phone=None,
            status=LeadStatus(candidate.status),
            assigned_to=None,
            matched_on=matched_on,
            accessible=False,
        )

    return LeadDuplicateCandidate(
        id=candidate.id,
        full_name=candidate.full_name,
        company_name=candidate.company_name,
        email=candidate.email,
        phone=candidate.phone,
        status=LeadStatus(candidate.status),
        assigned_to=candidate.assigned_to,
        matched_on=matched_on,
        accessible=True,
    )


class LeadService:
    """Business logic for Lead CRUD, assignment, archival, filtering, and duplicate warnings."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _validate_assignee(
        self,
        repo: LeadRepository,
        context: WorkspaceContext,
        assignee_id: UUID | None,
    ) -> None:
        if assignee_id is None:
            return
        is_member = await repo.is_active_workspace_member(
            workspace_id=context.workspace.id,
            user_id=assignee_id,
        )
        if not is_member:
            raise AppError(
                code="invalid_assignee",
                message="Lead assignee must be an active member of this workspace",
                status_code=422,
            )

    async def _find_duplicates(
        self,
        repo: LeadRepository,
        context: WorkspaceContext,
        *,
        email: str | None,
        phone_normalized: str | None,
        exclude_lead_id: UUID | None = None,
    ) -> list[LeadDuplicateCandidate]:
        candidates = await repo.find_duplicate_candidates(
            workspace_id=context.workspace.id,
            normalized_email=email,
            phone_normalized=phone_normalized,
            exclude_lead_id=exclude_lead_id,
        )
        return [
            _to_duplicate_candidate(
                candidate,
                target_email=email,
                target_phone_norm=phone_normalized,
                context=context,
            )
            for candidate in candidates
        ]

    async def list_leads(
        self,
        context: WorkspaceContext,
        *,
        search: str | None = None,
        status: LeadStatus | None = None,
        source: LeadSource | None = None,
        assigned_to: UUID | None = None,
        unassigned: bool = False,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        include_archived: bool = False,
        sort_by: LeadSortField = LeadSortField.CREATED_AT,
        sort_dir: SortDirection = SortDirection.DESC,
        page: int = 1,
        page_size: int = 25,
    ) -> LeadListResponse:
        if created_from is not None and created_to is not None and created_from > created_to:
            raise AppError(
                code="invalid_date_range",
                message="created_from must be earlier than or equal to created_to",
                status_code=422,
            )

        if has_permission(context.role, Permission.RECORDS_READ_ALL):
            scoped_user_id: UUID | None = None
        elif has_permission(context.role, Permission.RECORDS_READ_OWN):
            scoped_user_id = context.principal.user_id
        else:
            raise AppError(
                code="forbidden",
                message="You do not have permission to read leads",
                status_code=403,
            )

        clean_search = search.strip() if search and search.strip() else None

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            rows, total = await repo.list_leads(
                workspace_id=context.workspace.id,
                scoped_user_id=scoped_user_id,
                search=clean_search,
                status=status,
                source=source,
                assigned_to=assigned_to,
                unassigned=unassigned,
                created_from=created_from,
                created_to=created_to,
                include_archived=include_archived,
                sort_by=sort_by,
                sort_dir=sort_dir,
                page=page,
                page_size=page_size,
            )

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return LeadListResponse(
            items=[
                _to_lead_response(row.lead, assignee_display_name=row.assignee_display_name)
                for row in rows
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def create_lead(
        self,
        context: WorkspaceContext,
        payload: LeadCreateRequest,
    ) -> LeadMutationResponse:
        require_permission(context.role, Permission.RECORDS_CREATE)

        assignee_id = (
            payload.assigned_to
            if "assigned_to" in payload.model_fields_set
            else context.principal.user_id
        )
        if assignee_id is not None and assignee_id != context.principal.user_id:
            require_permission(context.role, Permission.LEADS_ASSIGN)

        normalized_email = normalize_lead_email(
            str(payload.email) if payload.email is not None else None
        )
        display_phone, phone_normalized = normalize_lead_phone(payload.phone)
        if payload.full_name is None:
            raise AppError(
                code="validation_error",
                message="Either first_name or full_name is required",
                status_code=422,
            )
        full_name = payload.full_name

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            await self._validate_assignee(repo, context, assignee_id)

            duplicates = await self._find_duplicates(
                repo,
                context,
                email=normalized_email,
                phone_normalized=phone_normalized,
            )

            lead = await repo.create(
                workspace_id=context.workspace.id,
                first_name=payload.first_name,
                last_name=payload.last_name,
                full_name=full_name,
                email=normalized_email,
                phone=display_phone,
                phone_normalized=phone_normalized,
                company_name=payload.company_name,
                job_title=payload.job_title,
                source=payload.source.value,
                status=payload.status.value,
                notes=payload.notes,
                assigned_to=assignee_id,
                created_by=context.principal.user_id,
            )
            assignee_name = await repo.get_assignee_display_name(lead.assigned_to)

        return LeadMutationResponse(
            lead=_to_lead_response(lead, assignee_display_name=assignee_name),
            duplicate_candidates=duplicates,
        )

    async def get_lead(
        self,
        context: WorkspaceContext,
        lead_id: UUID,
    ) -> LeadDetailResponse:
        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            lead = await repo.get_by_id(workspace_id=context.workspace.id, lead_id=lead_id)
            if lead is None:
                raise AppError(code="not_found", message="Lead not found", status_code=404)

            if not can_access_record(
                role=context.role,
                actor_user_id=context.principal.user_id,
                owner_user_id=lead.assigned_to,
                created_by=lead.created_by,
                write=False,
            ):
                raise AppError(
                    code="forbidden",
                    message="You do not have permission to view this lead",
                    status_code=403,
                )

            assignee_name = await repo.get_assignee_display_name(lead.assigned_to)
            duplicates = await self._find_duplicates(
                repo,
                context,
                email=lead.email,
                phone_normalized=lead.phone_normalized,
                exclude_lead_id=lead.id,
            )

        return LeadDetailResponse(
            lead=_to_lead_response(lead, assignee_display_name=assignee_name),
            duplicate_candidates=duplicates,
        )

    async def update_lead(
        self,
        context: WorkspaceContext,
        lead_id: UUID,
        payload: LeadUpdateRequest,
    ) -> LeadMutationResponse:
        fields = payload.model_fields_set

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            lead = await repo.get_by_id(
                workspace_id=context.workspace.id,
                lead_id=lead_id,
                for_update=True,
            )
            if lead is None:
                raise AppError(code="not_found", message="Lead not found", status_code=404)

            if not can_access_record(
                role=context.role,
                actor_user_id=context.principal.user_id,
                owner_user_id=lead.assigned_to,
                created_by=lead.created_by,
                write=True,
            ):
                raise AppError(
                    code="forbidden",
                    message="You do not have permission to update this lead",
                    status_code=403,
                )

            if lead.archived_at is not None:
                raise AppError(
                    code="lead_archived",
                    message="Archived leads cannot be modified",
                    status_code=409,
                )

            if "status" in fields:
                if payload.status is None:
                    raise AppError(
                        code="validation_error",
                        message="Lead status cannot be null",
                        status_code=422,
                    )
                validate_lead_status_transition(LeadStatus(lead.status), payload.status)
                lead.status = payload.status.value

            if "source" in fields:
                if payload.source is None:
                    raise AppError(
                        code="validation_error",
                        message="Lead source cannot be null",
                        status_code=422,
                    )
                lead.source = payload.source.value

            if "assigned_to" in fields and payload.assigned_to != lead.assigned_to:
                require_permission(context.role, Permission.LEADS_ASSIGN)
                await self._validate_assignee(repo, context, payload.assigned_to)
                lead.assigned_to = payload.assigned_to

            if any(name_field in fields for name_field in ("first_name", "last_name", "full_name")):
                next_first = payload.first_name if "first_name" in fields else lead.first_name
                next_last = payload.last_name if "last_name" in fields else lead.last_name
                next_full = payload.full_name if "full_name" in fields else None
                try:
                    resolved_first, resolved_last, resolved_full = resolve_lead_names(
                        first_name=next_first,
                        last_name=next_last,
                        full_name=next_full,
                    )
                except ValueError as exc:
                    raise AppError(
                        code="validation_error",
                        message=str(exc),
                        status_code=422,
                    ) from exc
                if len(resolved_full) > 200:
                    raise AppError(
                        code="validation_error",
                        message="Lead full_name must be 200 characters or fewer",
                        status_code=422,
                    )
                lead.first_name = resolved_first
                lead.last_name = resolved_last
                lead.full_name = resolved_full

            if "email" in fields:
                lead.email = normalize_lead_email(
                    str(payload.email) if payload.email is not None else None
                )

            if "phone" in fields:
                display_phone, phone_normalized = normalize_lead_phone(payload.phone)
                lead.phone = display_phone
                lead.phone_normalized = phone_normalized

            if "company_name" in fields:
                lead.company_name = payload.company_name
            if "job_title" in fields:
                lead.job_title = payload.job_title
            if "notes" in fields:
                lead.notes = payload.notes

            if fields:
                lead.updated_at = datetime.now(tz=UTC)
                await context.session.flush()

            assignee_name = await repo.get_assignee_display_name(lead.assigned_to)
            duplicates = await self._find_duplicates(
                repo,
                context,
                email=lead.email,
                phone_normalized=lead.phone_normalized,
                exclude_lead_id=lead.id,
            )

        return LeadMutationResponse(
            lead=_to_lead_response(lead, assignee_display_name=assignee_name),
            duplicate_candidates=duplicates,
        )

    async def assign_lead(
        self,
        context: WorkspaceContext,
        lead_id: UUID,
        payload: LeadAssignRequest,
    ) -> LeadResponse:
        require_permission(context.role, Permission.LEADS_ASSIGN)

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            lead = await repo.get_by_id(
                workspace_id=context.workspace.id,
                lead_id=lead_id,
                for_update=True,
            )
            if lead is None:
                raise AppError(code="not_found", message="Lead not found", status_code=404)
            if lead.archived_at is not None:
                raise AppError(
                    code="lead_archived",
                    message="Archived leads cannot be assigned",
                    status_code=409,
                )

            await self._validate_assignee(repo, context, payload.assigned_to)
            lead.assigned_to = payload.assigned_to
            lead.updated_at = datetime.now(tz=UTC)
            await context.session.flush()
            assignee_name = await repo.get_assignee_display_name(lead.assigned_to)

        return _to_lead_response(lead, assignee_display_name=assignee_name)

    async def archive_lead(
        self,
        context: WorkspaceContext,
        lead_id: UUID,
    ) -> LeadResponse:
        now = datetime.now(tz=UTC)

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            lead = await repo.get_by_id(
                workspace_id=context.workspace.id,
                lead_id=lead_id,
                for_update=True,
            )
            if lead is None:
                raise AppError(code="not_found", message="Lead not found", status_code=404)

            if not can_access_record(
                role=context.role,
                actor_user_id=context.principal.user_id,
                owner_user_id=lead.assigned_to,
                created_by=lead.created_by,
                write=True,
            ):
                raise AppError(
                    code="forbidden",
                    message="You do not have permission to archive this lead",
                    status_code=403,
                )

            if lead.archived_at is not None:
                raise AppError(
                    code="lead_archived",
                    message="This lead is already archived",
                    status_code=409,
                )

            lead.archived_at = now
            lead.updated_at = now
            await context.session.flush()
            assignee_name = await repo.get_assignee_display_name(lead.assigned_to)

        return _to_lead_response(lead, assignee_display_name=assignee_name)

    async def check_duplicates(
        self,
        context: WorkspaceContext,
        payload: LeadDuplicateCheckRequest,
    ) -> list[LeadDuplicateCandidate]:
        require_permission(context.role, Permission.RECORDS_CREATE)

        normalized_email = normalize_lead_email(
            str(payload.email) if payload.email is not None else None
        )
        _, phone_normalized = normalize_lead_phone(payload.phone)
        if normalized_email is None and phone_normalized is None:
            return []

        async with context.session.begin():
            await set_transaction_context(
                context.session,
                user_id=context.principal.user_id,
                workspace_id=context.workspace.id,
            )
            repo = LeadRepository(context.session)
            return await self._find_duplicates(
                repo,
                context,
                email=normalized_email,
                phone_normalized=phone_normalized,
                exclude_lead_id=payload.exclude_lead_id,
            )
