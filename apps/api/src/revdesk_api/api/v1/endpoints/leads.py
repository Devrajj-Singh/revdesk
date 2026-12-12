"""Workspace-scoped Lead management API routes (Issue #11)."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from revdesk_api.core.leads import LeadSortField, LeadSource, LeadStatus, SortDirection
from revdesk_api.core.permissions import Permission
from revdesk_api.dependencies.permissions import require_workspace_permission
from revdesk_api.dependencies.workspace import WorkspaceContext, get_workspace_context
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
from revdesk_api.services.leads import LeadService

router = APIRouter(prefix="/workspaces/{workspace_id}/leads", tags=["leads"])


@router.get(
    "",
    response_model=LeadListResponse,
    summary="List, search, filter, and sort workspace leads",
)
async def list_leads(
    search: str | None = Query(default=None, max_length=120),
    status_filter: LeadStatus | None = Query(default=None, alias="status"),
    source: LeadSource | None = Query(default=None),
    assigned_to: UUID | None = Query(default=None),
    unassigned: bool = Query(default=False),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: LeadSortField = Query(default=LeadSortField.CREATED_AT),
    sort_dir: SortDirection = Query(default=SortDirection.DESC),
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=25, ge=1, le=100),
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.RECORDS_READ_OWN)),
) -> LeadListResponse:
    """List leads visible to the caller with server-side filtering, sorting, and pagination."""
    return await LeadService(context.session).list_leads(
        context,
        search=search,
        status=status_filter,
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


@router.post(
    "",
    response_model=LeadMutationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create workspace lead",
)
async def create_lead(
    payload: LeadCreateRequest,
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.RECORDS_CREATE)),
) -> LeadMutationResponse:
    """Create a lead and return workspace-scoped duplicate candidates without auto-merging."""
    return await LeadService(context.session).create_lead(context, payload)


@router.post(
    "/duplicate-check",
    response_model=list[LeadDuplicateCandidate],
    summary="Check duplicate lead candidates",
)
async def check_lead_duplicates(
    payload: LeadDuplicateCheckRequest,
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.RECORDS_CREATE)),
) -> list[LeadDuplicateCandidate]:
    """Return non-archived duplicate lead candidates matched on normalized email or phone."""
    return await LeadService(context.session).check_duplicates(context, payload)


@router.get(
    "/{lead_id}",
    response_model=LeadDetailResponse,
    summary="Get lead detail",
)
async def get_lead(
    lead_id: UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
) -> LeadDetailResponse:
    """Return lead detail and any matching duplicate candidates if caller may view it."""
    return await LeadService(context.session).get_lead(context, lead_id)


@router.patch(
    "/{lead_id}",
    response_model=LeadMutationResponse,
    summary="Update lead",
)
async def update_lead(
    lead_id: UUID,
    payload: LeadUpdateRequest,
    context: WorkspaceContext = Depends(get_workspace_context),
) -> LeadMutationResponse:
    """Update lead fields and status with ownership, transition, and duplicate checks."""
    return await LeadService(context.session).update_lead(context, lead_id, payload)


@router.post(
    "/{lead_id}/assign",
    response_model=LeadResponse,
    summary="Assign or reassign lead",
)
async def assign_lead(
    lead_id: UUID,
    payload: LeadAssignRequest,
    context: WorkspaceContext = Depends(require_workspace_permission(Permission.LEADS_ASSIGN)),
) -> LeadResponse:
    """Assign a lead to an active workspace member (owner/admin/manager only)."""
    return await LeadService(context.session).assign_lead(context, lead_id, payload)


@router.post(
    "/{lead_id}/archive",
    response_model=LeadResponse,
    summary="Archive lead",
)
@router.delete(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Archive lead (DELETE alias)",
)
async def archive_lead(
    lead_id: UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
) -> LeadResponse:
    """Soft-archive an accessible lead while preserving historical data."""
    return await LeadService(context.session).archive_lead(context, lead_id)
