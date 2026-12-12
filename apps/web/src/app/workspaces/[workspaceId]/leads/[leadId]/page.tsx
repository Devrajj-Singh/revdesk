"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArrowLeft, Building2, Pencil, UserCheck } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { DuplicateCandidatesAlert } from "@/features/leads/duplicate-candidates-alert";
import {
  leadSourceLabel,
  leadStatusBadgeVariant,
  leadStatusLabel,
} from "@/features/leads/lead-constants";
import { LeadFeedbackBanner } from "@/features/leads/lead-feedback-banner";
import { LeadForm } from "@/features/leads/lead-form";
import {
  ApiClientError,
  archiveLead,
  assignLead,
  fetchLeadDetail,
  fetchWorkspaceDetail,
  fetchWorkspaceMembers,
  updateLead,
} from "@/lib/api-client";
import type { LeadUpdateInput } from "@/types/leads";

function LeadDetailContent({ workspaceId, leadId }: { workspaceId: string; leadId: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { accessToken, user } = useSupabaseSession();

  const [isEditing, setIsEditing] = useState(false);
  const [selectedAssignee, setSelectedAssignee] = useState<string | null>(null);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [assignError, setAssignError] = useState<string | null>(null);
  const [archiveError, setArchiveError] = useState<string | null>(null);
  const clearFeedback = useCallback(() => setFeedback(null), []);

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

  const leadQuery = useQuery({
    queryKey: ["lead-detail", workspaceId, leadId, user?.id],
    queryFn: () => fetchLeadDetail(accessToken!, workspaceId, leadId),
    enabled: Boolean(accessToken && workspaceId && leadId),
  });

  useEffect(() => {
    const err = workspaceQuery.error ?? leadQuery.error;
    if (err instanceof ApiClientError && err.status === 403) {
      router.replace("/forbidden");
    }
  }, [router, workspaceQuery.error, leadQuery.error]);

  const updateMutation = useMutation({
    mutationFn: (payload: LeadUpdateInput) =>
      updateLead(accessToken!, workspaceId, leadId, payload),
    onSuccess: (result) => {
      setIsEditing(false);
      setFeedback(`Saved changes to "${result.lead.full_name}".`);
      void queryClient.invalidateQueries({ queryKey: ["lead-detail", workspaceId, leadId] });
      void queryClient.invalidateQueries({ queryKey: ["leads", workspaceId] });
    },
  });

  const assignMutation = useMutation({
    mutationFn: (assigneeId: string | null) =>
      assignLead(accessToken!, workspaceId, leadId, assigneeId),
    onSuccess: (updated) => {
      setAssignError(null);
      setSelectedAssignee(null);
      setFeedback(
        updated.assigned_to_display_name
          ? `Lead assigned to ${updated.assigned_to_display_name}.`
          : updated.assigned_to
            ? "Lead assignment updated."
            : "Lead marked unassigned.",
      );
      void queryClient.invalidateQueries({ queryKey: ["lead-detail", workspaceId, leadId] });
      void queryClient.invalidateQueries({ queryKey: ["leads", workspaceId] });
    },
    onError: (error) => {
      setAssignError(error instanceof ApiClientError ? error.message : "Failed to assign lead.");
    },
  });

  const archiveMutation = useMutation({
    mutationFn: () => archiveLead(accessToken!, workspaceId, leadId),
    onSuccess: () => {
      setIsEditing(false);
      setArchiveError(null);
      setConfirmArchive(false);
      setFeedback("Lead archived. Historical record data remains preserved.");
      void queryClient.invalidateQueries({ queryKey: ["lead-detail", workspaceId, leadId] });
      void queryClient.invalidateQueries({ queryKey: ["leads", workspaceId] });
    },
    onError: (error) => {
      setArchiveError(error instanceof ApiClientError ? error.message : "Failed to archive lead.");
    },
  });

  if (workspaceQuery.isLoading || leadQuery.isLoading) {
    return <p className="text-sm text-muted-foreground">Loading lead record...</p>;
  }

  if (leadQuery.isError) {
    return (
      <div className="mx-auto max-w-xl space-y-4">
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          {leadQuery.error instanceof ApiClientError
            ? leadQuery.error.message
            : "Unable to load lead."}
        </div>
        <Link
          href={`/workspaces/${workspaceId}/leads`}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          <span>Back to Leads</span>
        </Link>
      </div>
    );
  }

  const workspace = workspaceQuery.data;
  const detail = leadQuery.data;
  if (!workspace || !detail || !user || !accessToken) {
    return null;
  }

  const { lead, duplicate_candidates: duplicates } = detail;
  const isArchived = Boolean(lead.archived_at);
  const role = workspace.role;
  const canAssign = role === "owner" || role === "admin" || role === "manager";
  const members = membersQuery.data ?? [];
  const activeMembers = members.filter((member) => member.status === "active");
  const assigneeSelectValue =
    selectedAssignee !== null ? selectedAssignee : (lead.assigned_to ?? "");

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            href={`/workspaces/${workspaceId}/leads`}
            className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="size-3.5" aria-hidden="true" />
            <span>Back to {workspace.name} Leads</span>
          </Link>

          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{lead.full_name}</h1>
            <Badge variant={leadStatusBadgeVariant(lead.status)}>
              {leadStatusLabel(lead.status)}
            </Badge>
            <Badge variant="neutral">{leadSourceLabel(lead.source)}</Badge>
            {isArchived ? <Badge variant="danger">Archived</Badge> : null}
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            {lead.company_name ? (
              <span className="inline-flex items-center gap-1">
                <Building2 className="size-3.5" aria-hidden="true" />
                <span>
                  {lead.company_name}
                  {lead.job_title ? ` · ${lead.job_title}` : ""}
                </span>
              </span>
            ) : lead.job_title ? (
              <span>{lead.job_title}</span>
            ) : null}
            <span>Created {new Date(lead.created_at).toLocaleString()}</span>
            <span>Updated {new Date(lead.updated_at).toLocaleString()}</span>
          </div>
        </div>
      </div>

      <LeadFeedbackBanner message={feedback} onDismiss={clearFeedback} />

      {isArchived ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
          This lead was archived on {new Date(lead.archived_at!).toLocaleString()}. Archived records
          are preserved read-only and excluded from default list views.
        </div>
      ) : null}

      <DuplicateCandidatesAlert
        candidates={duplicates}
        workspaceId={workspaceId}
        title="Potential duplicate leads matching this email or phone"
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="space-y-1">
                <CardTitle>Lead Details</CardTitle>
                <CardDescription>
                  {isEditing
                    ? "Update contact fields, qualification status, or discovery notes."
                    : "Review lead contact details, qualification status, and discovery notes."}
                </CardDescription>
              </div>
              {!isArchived && !isEditing ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    updateMutation.reset();
                    setFeedback(null);
                    setIsEditing(true);
                  }}
                >
                  <Pencil className="size-3.5" aria-hidden="true" />
                  <span>Edit Lead</span>
                </Button>
              ) : null}
            </CardHeader>
            <CardContent>
              {isEditing ? (
                <LeadForm
                  key={`${lead.id}:${lead.updated_at}`}
                  workspaceId={workspaceId}
                  accessToken={accessToken}
                  currentUserId={user.id}
                  canAssign={canAssign}
                  showAssigneeField={false}
                  members={members}
                  initialLead={lead}
                  isSubmitting={updateMutation.isPending}
                  serverError={
                    updateMutation.error instanceof ApiClientError
                      ? updateMutation.error
                      : updateMutation.error
                        ? "Unable to save lead changes."
                        : null
                  }
                  submitLabel="Save Changes"
                  onCancel={() => {
                    updateMutation.reset();
                    setIsEditing(false);
                  }}
                  onSubmitValues={(values) => {
                    setFeedback(null);
                    updateMutation.mutate(values);
                  }}
                />
              ) : (
                <dl className="grid gap-4 text-sm sm:grid-cols-2">
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">First name</dt>
                    <dd className="text-foreground">{lead.first_name || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Last name</dt>
                    <dd className="text-foreground">{lead.last_name || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Email</dt>
                    <dd className="font-mono text-foreground">{lead.email || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Phone</dt>
                    <dd className="text-foreground">{lead.phone || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Company</dt>
                    <dd className="text-foreground">{lead.company_name || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Job title</dt>
                    <dd className="text-foreground">{lead.job_title || "—"}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Source</dt>
                    <dd className="text-foreground">{leadSourceLabel(lead.source)}</dd>
                  </div>
                  <div className="space-y-1">
                    <dt className="text-xs font-medium text-muted-foreground">Status</dt>
                    <dd>
                      <Badge variant={leadStatusBadgeVariant(lead.status)}>
                        {leadStatusLabel(lead.status)}
                      </Badge>
                    </dd>
                  </div>
                  <div className="space-y-1 sm:col-span-2">
                    <dt className="text-xs font-medium text-muted-foreground">Notes</dt>
                    <dd className="rounded-lg border border-border bg-muted/20 p-3 whitespace-pre-wrap text-foreground">
                      {lead.notes || "No notes recorded."}
                    </dd>
                  </div>
                </dl>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <UserCheck className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Owner Assignment</CardTitle>
              </div>
              <CardDescription>
                {canAssign
                  ? "Assign or reassign this lead to an active member of this workspace."
                  : "Only owners, admins, and managers can assign leads to teammates."}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {assignError ? (
                <div
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-900"
                >
                  {assignError}
                </div>
              ) : null}

              {canAssign ? (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="detail-assign-select">Workspace owner</Label>
                    <Select
                      id="detail-assign-select"
                      disabled={isArchived || assignMutation.isPending}
                      value={assigneeSelectValue}
                      onChange={(event) => setSelectedAssignee(event.target.value)}
                    >
                      <option value="">Unassigned</option>
                      {activeMembers.map((member) => (
                        <option key={member.user_id} value={member.user_id}>
                          {member.display_name || member.user_id} ({member.role})
                        </option>
                      ))}
                    </Select>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    className="w-full"
                    disabled={isArchived || assignMutation.isPending}
                    onClick={() => assignMutation.mutate(assigneeSelectValue || null)}
                  >
                    {assignMutation.isPending ? "Updating..." : "Update assignee"}
                  </Button>
                </>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Current assignee:{" "}
                  <span className="font-medium text-foreground">
                    {lead.assigned_to_display_name || lead.assigned_to || "Unassigned"}
                  </span>
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Archive className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Archive Lead</CardTitle>
              </div>
              <CardDescription>
                Archiving hides this lead from default queues while preserving historical records.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {archiveError ? (
                <div
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-900"
                >
                  {archiveError}
                </div>
              ) : null}

              {isArchived ? (
                <p className="text-xs text-muted-foreground">This lead is already archived.</p>
              ) : confirmArchive ? (
                <div className="space-y-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-950">
                  <p className="font-medium">
                    Confirm archiving {lead.full_name}? It will no longer appear in active lead
                    lists or be editable.
                  </p>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="destructive"
                      disabled={archiveMutation.isPending}
                      onClick={() => archiveMutation.mutate()}
                    >
                      {archiveMutation.isPending ? "Archiving..." : "Confirm archive"}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setConfirmArchive(false)}
                    >
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  variant="destructive"
                  className="w-full"
                  onClick={() => setConfirmArchive(true)}
                >
                  Archive lead
                </Button>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function LeadDetailRouteBoundary() {
  const params = useParams<{ workspaceId: string; leadId: string }>();
  return (
    <LeadDetailContent
      key={`${params.workspaceId}:${params.leadId}`}
      workspaceId={params.workspaceId}
      leadId={params.leadId}
    />
  );
}

export default function LeadDetailPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Loading lead...</p>}>
      <LeadDetailRouteBoundary />
    </Suspense>
  );
}
