"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MailPlus, Settings, Shield, Trash2, UserPlus, Users } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import {
  ApiClientError,
  createWorkspaceInvitation,
  fetchWorkspaceDetail,
  fetchWorkspaceInvitations,
  fetchWorkspaceMembers,
  removeWorkspaceMember,
  resendWorkspaceInvitation,
  revokeWorkspaceInvitation,
  updateWorkspaceMember,
} from "@/lib/api-client";
import type { InvitableRole, MembershipStatus, WorkspaceRole } from "@/types/workspaces";

const inviteSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  role: z.enum(["admin", "manager", "sales_rep"]),
});

type InviteFormValues = z.infer<typeof inviteSchema>;

function WorkspaceMembersContent() {
  const router = useRouter();
  const params = useParams<{ workspaceId: string }>();
  const workspaceId = params.workspaceId;
  const queryClient = useQueryClient();
  const { accessToken, user } = useSupabaseSession();

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const workspaceQuery = useQuery({
    queryKey: ["workspace", workspaceId, user?.id],
    queryFn: () => fetchWorkspaceDetail(accessToken!, workspaceId),
    enabled: Boolean(accessToken && workspaceId),
  });

  const membersQuery = useQuery({
    queryKey: ["workspace-members", workspaceId, user?.id],
    queryFn: () => fetchWorkspaceMembers(accessToken!, workspaceId),
    enabled: Boolean(accessToken && workspaceId),
  });

  const role = workspaceQuery.data?.role;
  const canManageTeam = role === "owner" || role === "admin";

  const invitationsQuery = useQuery({
    queryKey: ["workspace-invitations", workspaceId, user?.id],
    queryFn: () => fetchWorkspaceInvitations(accessToken!, workspaceId),
    enabled: Boolean(accessToken && workspaceId && canManageTeam),
  });

  useEffect(() => {
    if (workspaceQuery.error instanceof ApiClientError && workspaceQuery.error.status === 403) {
      router.replace("/forbidden");
    }
  }, [router, workspaceQuery.error]);

  const inviteForm = useForm<InviteFormValues>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "sales_rep" },
  });

  const inviteMutation = useMutation({
    mutationFn: (values: InviteFormValues) =>
      createWorkspaceInvitation(accessToken!, workspaceId, values),
    onSuccess: (result) => {
      setErrorMessage(null);
      if (result.email_sent) {
        setFeedback(`Invitation email sent to ${result.invitation.email}.`);
      } else if (result.delivery_status === "existing_user_sign_in_required") {
        setFeedback(
          `Invitation created for ${result.invitation.email}. They already have a Supabase account and can sign in to accept.`,
        );
      } else {
        setFeedback(
          `Invitation saved for ${result.invitation.email}, but email delivery is not configured on the API server.`,
        );
      }
      inviteForm.reset({ email: "", role: "sales_rep" });
      void queryClient.invalidateQueries({ queryKey: ["workspace-invitations", workspaceId] });
    },
    onError: (error) => {
      setFeedback(null);
      setErrorMessage(error instanceof ApiClientError ? error.message : "Failed to invite user.");
    },
  });

  const memberUpdateMutation = useMutation({
    mutationFn: ({
      targetUserId,
      body,
    }: {
      targetUserId: string;
      body: { role?: WorkspaceRole; status?: MembershipStatus };
    }) => updateWorkspaceMember(accessToken!, workspaceId, targetUserId, body),
    onSuccess: () => {
      setErrorMessage(null);
      setFeedback("Member updated.");
      void queryClient.invalidateQueries({ queryKey: ["workspace-members", workspaceId] });
    },
    onError: (error) => {
      setFeedback(null);
      setErrorMessage(error instanceof ApiClientError ? error.message : "Failed to update member.");
    },
  });

  const removeMemberMutation = useMutation({
    mutationFn: (targetUserId: string) =>
      removeWorkspaceMember(accessToken!, workspaceId, targetUserId),
    onSuccess: () => {
      setErrorMessage(null);
      setFeedback("Member removed.");
      void queryClient.invalidateQueries({ queryKey: ["workspace-members", workspaceId] });
    },
    onError: (error) => {
      setFeedback(null);
      setErrorMessage(error instanceof ApiClientError ? error.message : "Failed to remove member.");
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (invitationId: string) =>
      revokeWorkspaceInvitation(accessToken!, workspaceId, invitationId),
    onSuccess: () => {
      setErrorMessage(null);
      setFeedback("Invitation revoked.");
      void queryClient.invalidateQueries({ queryKey: ["workspace-invitations", workspaceId] });
    },
    onError: (error) => {
      setFeedback(null);
      setErrorMessage(
        error instanceof ApiClientError ? error.message : "Failed to revoke invitation.",
      );
    },
  });

  const resendMutation = useMutation({
    mutationFn: (invitationId: string) =>
      resendWorkspaceInvitation(accessToken!, workspaceId, invitationId),
    onSuccess: (result) => {
      setErrorMessage(null);
      if (result.email_sent) {
        setFeedback(`Fresh invitation email sent to ${result.invitation.email}.`);
      } else if (result.delivery_status === "existing_user_sign_in_required") {
        setFeedback(
          `Fresh invitation created for ${result.invitation.email}. Because they already have a Supabase Auth account, they can sign in and accept it on Workspaces or /invitations/accept.`,
        );
      } else {
        setFeedback(
          `Fresh invitation saved for ${result.invitation.email}, but email delivery is not configured on the API server.`,
        );
      }
      void queryClient.invalidateQueries({ queryKey: ["workspace-invitations", workspaceId] });
    },
    onError: (error) => {
      setFeedback(null);
      setErrorMessage(
        error instanceof ApiClientError ? error.message : "Failed to resend invitation.",
      );
    },
  });

  if (workspaceQuery.isLoading) {
    return <p className="text-sm text-muted-foreground">Loading workspace team...</p>;
  }

  const workspace = workspaceQuery.data;
  if (!workspace) {
    return null;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{workspace.name} — Team</h1>
            <Badge variant="info">{workspace.role}</Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            Active workspace members and role-based access assignments.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link
            href={`/workspaces/${workspaceId}/leads`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
          >
            <span>Leads</span>
          </Link>
          <Link
            href={`/workspaces/${workspaceId}/settings`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
          >
            <Settings className="size-3.5" aria-hidden="true" />
            <span>Workspace Settings</span>
          </Link>
        </div>
      </div>

      {feedback ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
          {feedback}
        </div>
      ) : null}

      {errorMessage ? (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
        >
          {errorMessage}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Users className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Workspace Members</CardTitle>
              </div>
              <CardDescription>
                Owner roles are immutable via member management. Admins cannot modify owners or
                escalate their own role.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {membersQuery.isLoading ? (
                <p className="text-sm text-muted-foreground">Loading members...</p>
              ) : (
                <div className="divide-y divide-border rounded-lg border border-border">
                  {(membersQuery.data ?? []).map((member) => {
                    const isSelf = member.user_id === user?.id;
                    const isOwner = member.role === "owner";
                    const editable = canManageTeam && !isOwner && !isSelf;

                    return (
                      <div
                        key={member.membership_id}
                        className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium">
                              {member.display_name || "Unnamed member"}
                            </span>
                            {isSelf ? <Badge variant="neutral">You</Badge> : null}
                            <Badge variant={member.status === "active" ? "success" : "danger"}>
                              {member.status}
                            </Badge>
                          </div>
                          <p className="font-mono text-xs text-muted-foreground">
                            {member.user_id}
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          {editable ? (
                            <>
                              <Select
                                aria-label={`Role for ${member.display_name || member.user_id}`}
                                value={member.role}
                                onChange={(event) =>
                                  memberUpdateMutation.mutate({
                                    targetUserId: member.user_id,
                                    body: { role: event.target.value as InvitableRole },
                                  })
                                }
                                className="h-8 w-32 text-xs"
                              >
                                <option value="admin">admin</option>
                                <option value="manager">manager</option>
                                <option value="sales_rep">sales_rep</option>
                              </Select>

                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() =>
                                  memberUpdateMutation.mutate({
                                    targetUserId: member.user_id,
                                    body: {
                                      status: member.status === "active" ? "suspended" : "active",
                                    },
                                  })
                                }
                              >
                                {member.status === "active" ? "Suspend" : "Activate"}
                              </Button>

                              <Button
                                type="button"
                                variant="destructive"
                                size="sm"
                                onClick={() => removeMemberMutation.mutate(member.user_id)}
                                aria-label={`Remove ${member.display_name || member.user_id}`}
                              >
                                <Trash2 className="size-3.5" aria-hidden="true" />
                              </Button>
                            </>
                          ) : (
                            <Badge variant="info">
                              <Shield className="size-3" aria-hidden="true" />
                              <span>{member.role}</span>
                            </Badge>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          {canManageTeam ? (
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <MailPlus className="size-4 text-muted-foreground" aria-hidden="true" />
                  <CardTitle>Invitations</CardTitle>
                </div>
                <CardDescription>
                  Invitations require verified email matching and expire automatically.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {invitationsQuery.isLoading ? (
                  <p className="text-sm text-muted-foreground">Loading invitations...</p>
                ) : (invitationsQuery.data ?? []).length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No invitations sent for this workspace yet.
                  </p>
                ) : (
                  <div className="divide-y divide-border rounded-lg border border-border">
                    {(invitationsQuery.data ?? []).map((inv) => (
                      <div
                        key={inv.id}
                        className="flex flex-col gap-2 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium">{inv.email}</span>
                            <Badge variant="info">{inv.role}</Badge>
                            <Badge
                              variant={
                                inv.status === "accepted"
                                  ? "success"
                                  : inv.status === "pending"
                                    ? "warning"
                                    : "neutral"
                              }
                            >
                              {inv.status}
                            </Badge>
                          </div>
                          <p className="text-xs text-muted-foreground">
                            Expires {new Date(inv.expires_at).toLocaleString()}
                          </p>
                        </div>

                        {inv.status === "pending" || inv.status === "expired" ? (
                          <div className="flex flex-wrap gap-2">
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => resendMutation.mutate(inv.id)}
                              disabled={resendMutation.isPending}
                            >
                              Resend
                            </Button>
                            {inv.status === "pending" ? (
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => revokeMutation.mutate(inv.id)}
                                disabled={revokeMutation.isPending}
                              >
                                Revoke
                              </Button>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          ) : null}
        </div>

        <div>
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <UserPlus className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Invite teammate</CardTitle>
              </div>
              <CardDescription>
                {canManageTeam
                  ? "Invite a teammate via Supabase Auth with an assigned CRM role."
                  : "Only workspace owners and admins can invite new teammates."}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {canManageTeam ? (
                <form
                  onSubmit={inviteForm.handleSubmit((values) => inviteMutation.mutate(values))}
                  className="space-y-4"
                  noValidate
                >
                  <div className="space-y-1.5">
                    <Label htmlFor="invite-email">Teammate email</Label>
                    <Input
                      id="invite-email"
                      type="email"
                      placeholder="teammate@agency.example"
                      aria-invalid={Boolean(inviteForm.formState.errors.email)}
                      {...inviteForm.register("email")}
                    />
                    {inviteForm.formState.errors.email ? (
                      <p className="text-xs text-red-700">
                        {inviteForm.formState.errors.email.message}
                      </p>
                    ) : null}
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="invite-role">Role</Label>
                    <Select id="invite-role" {...inviteForm.register("role")}>
                      <option value="sales_rep">Sales Rep</option>
                      <option value="manager">Manager</option>
                      <option value="admin">Admin</option>
                    </Select>
                  </div>

                  <Button type="submit" className="w-full" disabled={inviteMutation.isPending}>
                    {inviteMutation.isPending ? "Sending invitation..." : "Send invitation"}
                  </Button>
                </form>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Your current role (<span className="font-mono">{workspace.role}</span>) does not
                  permit managing workspace memberships.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function WorkspaceMembersPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Loading workspace team...</p>}>
      <WorkspaceMembersContent />
    </Suspense>
  );
}
