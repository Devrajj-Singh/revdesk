import { apiRequest } from "./client";
import type {
  InvitableRole,
  Invitation,
  InvitationAcceptResponse,
  InvitationCreateResponse,
  MembershipStatus,
  MeResponse,
  PendingInvitation,
  Profile,
  WorkspaceDetail,
  WorkspaceMember,
  WorkspaceMembershipSummary,
  WorkspaceRole,
} from "@/types/workspaces";

export function fetchMe(accessToken: string): Promise<MeResponse> {
  return apiRequest<MeResponse>("/api/v1/me", { accessToken });
}

export function updateMyProfile(
  accessToken: string,
  body: { display_name?: string | null; avatar_url?: string | null },
): Promise<Profile> {
  return apiRequest<Profile>("/api/v1/me", {
    method: "PATCH",
    accessToken,
    body,
  });
}

export function fetchWorkspaces(accessToken: string): Promise<WorkspaceMembershipSummary[]> {
  return apiRequest<WorkspaceMembershipSummary[]>("/api/v1/workspaces", { accessToken });
}

export function createWorkspace(
  accessToken: string,
  body: { name: string; slug: string; default_currency?: string },
): Promise<WorkspaceDetail> {
  return apiRequest<WorkspaceDetail>("/api/v1/workspaces", {
    method: "POST",
    accessToken,
    body,
  });
}

export function fetchWorkspaceDetail(
  accessToken: string,
  workspaceId: string,
): Promise<WorkspaceDetail> {
  return apiRequest<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}`, {
    accessToken,
    workspaceId,
  });
}

export function updateWorkspace(
  accessToken: string,
  workspaceId: string,
  body: { name?: string; default_currency?: string },
): Promise<WorkspaceDetail> {
  return apiRequest<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}`, {
    method: "PATCH",
    accessToken,
    workspaceId,
    body,
  });
}

export function fetchWorkspaceMembers(
  accessToken: string,
  workspaceId: string,
): Promise<WorkspaceMember[]> {
  return apiRequest<WorkspaceMember[]>(`/api/v1/workspaces/${workspaceId}/members`, {
    accessToken,
    workspaceId,
  });
}

export function updateWorkspaceMember(
  accessToken: string,
  workspaceId: string,
  userId: string,
  body: { role?: WorkspaceRole; status?: MembershipStatus },
): Promise<WorkspaceMember> {
  return apiRequest<WorkspaceMember>(`/api/v1/workspaces/${workspaceId}/members/${userId}`, {
    method: "PATCH",
    accessToken,
    workspaceId,
    body,
  });
}

export function removeWorkspaceMember(
  accessToken: string,
  workspaceId: string,
  userId: string,
): Promise<void> {
  return apiRequest<void>(`/api/v1/workspaces/${workspaceId}/members/${userId}`, {
    method: "DELETE",
    accessToken,
    workspaceId,
  });
}

export function fetchWorkspaceInvitations(
  accessToken: string,
  workspaceId: string,
): Promise<Invitation[]> {
  return apiRequest<Invitation[]>(`/api/v1/workspaces/${workspaceId}/invitations`, {
    accessToken,
    workspaceId,
  });
}

export function createWorkspaceInvitation(
  accessToken: string,
  workspaceId: string,
  body: { email: string; role: InvitableRole },
): Promise<InvitationCreateResponse> {
  return apiRequest<InvitationCreateResponse>(`/api/v1/workspaces/${workspaceId}/invitations`, {
    method: "POST",
    accessToken,
    workspaceId,
    body,
  });
}

export function revokeWorkspaceInvitation(
  accessToken: string,
  workspaceId: string,
  invitationId: string,
): Promise<Invitation> {
  return apiRequest<Invitation>(
    `/api/v1/workspaces/${workspaceId}/invitations/${invitationId}/revoke`,
    {
      method: "POST",
      accessToken,
      workspaceId,
    },
  );
}

export function acceptInvitation(
  accessToken: string,
  token: string,
): Promise<InvitationAcceptResponse> {
  return apiRequest<InvitationAcceptResponse>("/api/v1/invitations/accept", {
    method: "POST",
    accessToken,
    body: { token },
  });
}

export function fetchPendingInvitations(accessToken: string): Promise<PendingInvitation[]> {
  return apiRequest<PendingInvitation[]>("/api/v1/invitations/pending", { accessToken });
}

export function acceptInvitationById(
  accessToken: string,
  invitationId: string,
): Promise<InvitationAcceptResponse> {
  return apiRequest<InvitationAcceptResponse>(`/api/v1/invitations/${invitationId}/accept`, {
    method: "POST",
    accessToken,
  });
}

export function resendWorkspaceInvitation(
  accessToken: string,
  workspaceId: string,
  invitationId: string,
): Promise<InvitationCreateResponse> {
  return apiRequest<InvitationCreateResponse>(
    `/api/v1/workspaces/${workspaceId}/invitations/${invitationId}/resend`,
    {
      method: "POST",
      accessToken,
      workspaceId,
    },
  );
}
