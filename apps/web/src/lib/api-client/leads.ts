import { apiRequest } from "./client";
import { buildLeadsQueryString } from "./leads-query";
import type {
  LeadCreateInput,
  LeadDetailResponse,
  LeadDuplicateCandidate,
  LeadListFilters,
  LeadListResponse,
  LeadMutationResponse,
  LeadRecord,
  LeadUpdateInput,
} from "@/types/leads";

export { buildLeadsQueryString };

export function fetchLeads(
  accessToken: string,
  workspaceId: string,
  filters: LeadListFilters = {},
): Promise<LeadListResponse> {
  const qs = buildLeadsQueryString(filters);
  return apiRequest<LeadListResponse>(`/api/v1/workspaces/${workspaceId}/leads${qs}`, {
    accessToken,
    workspaceId,
  });
}

export function createLead(
  accessToken: string,
  workspaceId: string,
  body: LeadCreateInput,
): Promise<LeadMutationResponse> {
  return apiRequest<LeadMutationResponse>(`/api/v1/workspaces/${workspaceId}/leads`, {
    method: "POST",
    accessToken,
    workspaceId,
    body,
  });
}

export function fetchLeadDetail(
  accessToken: string,
  workspaceId: string,
  leadId: string,
): Promise<LeadDetailResponse> {
  return apiRequest<LeadDetailResponse>(`/api/v1/workspaces/${workspaceId}/leads/${leadId}`, {
    accessToken,
    workspaceId,
  });
}

export function updateLead(
  accessToken: string,
  workspaceId: string,
  leadId: string,
  body: LeadUpdateInput,
): Promise<LeadMutationResponse> {
  return apiRequest<LeadMutationResponse>(`/api/v1/workspaces/${workspaceId}/leads/${leadId}`, {
    method: "PATCH",
    accessToken,
    workspaceId,
    body,
  });
}

export function assignLead(
  accessToken: string,
  workspaceId: string,
  leadId: string,
  assignedTo: string | null,
): Promise<LeadRecord> {
  return apiRequest<LeadRecord>(`/api/v1/workspaces/${workspaceId}/leads/${leadId}/assign`, {
    method: "POST",
    accessToken,
    workspaceId,
    body: { assigned_to: assignedTo },
  });
}

export function archiveLead(
  accessToken: string,
  workspaceId: string,
  leadId: string,
): Promise<LeadRecord> {
  return apiRequest<LeadRecord>(`/api/v1/workspaces/${workspaceId}/leads/${leadId}/archive`, {
    method: "POST",
    accessToken,
    workspaceId,
  });
}

export function checkLeadDuplicates(
  accessToken: string,
  workspaceId: string,
  body: { email?: string | null; phone?: string | null; exclude_lead_id?: string | null },
): Promise<LeadDuplicateCandidate[]> {
  return apiRequest<LeadDuplicateCandidate[]>(
    `/api/v1/workspaces/${workspaceId}/leads/duplicate-check`,
    {
      method: "POST",
      accessToken,
      workspaceId,
      body,
    },
  );
}
