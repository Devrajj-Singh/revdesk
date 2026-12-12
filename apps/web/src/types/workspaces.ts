export type WorkspaceRole = "owner" | "admin" | "manager" | "sales_rep";
export type InvitableRole = "admin" | "manager" | "sales_rep";
export type MembershipStatus = "active" | "suspended";
export type InvitationStatus = "pending" | "accepted" | "expired" | "revoked";

export interface Profile {
  id: string;
  display_name: string | null;
  avatar_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMembershipSummary {
  workspace_id: string;
  workspace_name: string;
  workspace_slug: string;
  default_currency: string;
  role: WorkspaceRole;
  status: MembershipStatus;
  joined_at: string;
}

export interface MeResponse {
  user_id: string;
  email: string | null;
  email_verified: boolean;
  email_verification_status: "verified" | "unverified" | "unavailable";
  profile: Profile;
  workspaces: WorkspaceMembershipSummary[];
}

export interface WorkspaceDetail {
  id: string;
  name: string;
  slug: string;
  default_currency: string;
  role: WorkspaceRole;
  status: MembershipStatus;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMember {
  membership_id: string;
  workspace_id: string;
  user_id: string;
  role: WorkspaceRole;
  status: MembershipStatus;
  display_name: string | null;
  avatar_url: string | null;
  joined_at: string;
  created_at: string;
}

export interface Invitation {
  id: string;
  workspace_id: string;
  email: string;
  role: InvitableRole;
  invited_by: string;
  status: InvitationStatus;
  expires_at: string;
  accepted_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface InvitationCreateResponse {
  invitation: Invitation;
  email_sent: boolean;
  delivery_status: "sent" | "existing_user_sign_in_required" | "not_configured";
}

export interface InvitationAcceptResponse {
  workspace_id: string;
  role: WorkspaceRole;
  status: MembershipStatus;
  invitation_id: string;
}

export interface PendingInvitation {
  id: string;
  workspace_id: string;
  workspace_name: string;
  workspace_slug: string;
  email: string;
  role: InvitableRole;
  expires_at: string;
  created_at: string;
}
