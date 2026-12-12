"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Plus,
  Search,
  Settings,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { DuplicateCandidatesAlert } from "@/features/leads/duplicate-candidates-alert";
import { LeadFeedbackBanner } from "@/features/leads/lead-feedback-banner";
import {
  LEAD_SOURCE_OPTIONS,
  LEAD_STATUS_OPTIONS,
  leadSourceLabel,
  leadStatusBadgeVariant,
  leadStatusLabel,
} from "@/features/leads/lead-constants";
import { LeadForm } from "@/features/leads/lead-form";
import {
  ApiClientError,
  createLead,
  fetchLeads,
  fetchWorkspaceDetail,
  fetchWorkspaceMembers,
} from "@/lib/api-client";
import type {
  LeadCreateInput,
  LeadDuplicateCandidate,
  LeadSortField,
  LeadSource,
  LeadStatus,
  SortDirection,
} from "@/types/leads";

function LeadsListContent({ workspaceId }: { workspaceId: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { accessToken, user } = useSupabaseSession();

  const [searchInput, setSearchInput] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<LeadStatus | "">("");
  const [sourceFilter, setSourceFilter] = useState<LeadSource | "">("");
  const [ownerFilter, setOwnerFilter] = useState<string>("");
  const [createdFrom, setCreatedFrom] = useState("");
  const [createdTo, setCreatedTo] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [sortBy, setSortBy] = useState<LeadSortField>("created_at");
  const [sortDir, setSortDir] = useState<SortDirection>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [createdDuplicates, setCreatedDuplicates] = useState<LeadDuplicateCandidate[]>([]);
  const [actionError, setActionError] = useState<string | null>(null);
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

  useEffect(() => {
    if (workspaceQuery.error instanceof ApiClientError && workspaceQuery.error.status === 403) {
      router.replace("/forbidden");
    }
  }, [router, workspaceQuery.error]);

  const isUnassignedFilter = ownerFilter === "__unassigned__";
  const assignedToFilter = ownerFilter && !isUnassignedFilter ? ownerFilter : undefined;

  const leadsQuery = useQuery({
    queryKey: [
      "leads",
      workspaceId,
      user?.id,
      searchTerm,
      statusFilter,
      sourceFilter,
      ownerFilter,
      createdFrom,
      createdTo,
      includeArchived,
      sortBy,
      sortDir,
      page,
      pageSize,
    ],
    queryFn: () =>
      fetchLeads(accessToken!, workspaceId, {
        search: searchTerm,
        status: statusFilter,
        source: sourceFilter,
        assigned_to: assignedToFilter,
        unassigned: isUnassignedFilter,
        created_from: createdFrom,
        created_to: createdTo,
        include_archived: includeArchived,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: pageSize,
      }),
    enabled: Boolean(accessToken && workspaceId),
  });

  const role = workspaceQuery.data?.role;
  const canAssign = role === "owner" || role === "admin" || role === "manager";
  const members = membersQuery.data ?? [];

  const createMutation = useMutation({
    mutationFn: (payload: LeadCreateInput) => createLead(accessToken!, workspaceId, payload),
    onSuccess: (result) => {
      setActionError(null);
      setFeedback(`Lead "${result.lead.full_name}" created.`);
      setCreatedDuplicates(result.duplicate_candidates);
      setShowCreateForm(false);
      setPage(1);
      void queryClient.invalidateQueries({ queryKey: ["leads", workspaceId] });
    },
  });

  const handleSortHeader = (field: LeadSortField) => {
    setPage(1);
    if (sortBy === field) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
      return;
    }
    setSortBy(field);
    setSortDir(field === "full_name" || field === "company_name" ? "asc" : "desc");
  };

  const resetFilters = () => {
    setSearchInput("");
    setSearchTerm("");
    setStatusFilter("");
    setSourceFilter("");
    setOwnerFilter("");
    setCreatedFrom("");
    setCreatedTo("");
    setIncludeArchived(false);
    setSortBy("created_at");
    setSortDir("desc");
    setPage(1);
  };

  if (workspaceQuery.isLoading) {
    return <p className="text-sm text-muted-foreground">Loading workspace leads...</p>;
  }

  const workspace = workspaceQuery.data;
  if (!workspace) {
    return null;
  }

  const listData = leadsQuery.data;
  const leads = listData?.items ?? [];
  const hasActiveFilters = Boolean(
    searchTerm ||
    statusFilter ||
    sourceFilter ||
    ownerFilter ||
    createdFrom ||
    createdTo ||
    includeArchived,
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{workspace.name} — Leads</h1>
            <Badge variant="info">{workspace.role}</Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            {role === "sales_rep"
              ? "Viewing leads assigned to or created by you inside this workspace."
              : "Capture, qualify, assign, search, and filter all workspace leads."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/workspaces/${workspaceId}/members`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
          >
            <Users className="size-3.5" aria-hidden="true" />
            <span>Team</span>
          </Link>
          <Link
            href={`/workspaces/${workspaceId}/settings`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
          >
            <Settings className="size-3.5" aria-hidden="true" />
            <span>Settings</span>
          </Link>
          <Button
            type="button"
            size="sm"
            onClick={() => {
              setFeedback(null);
              setActionError(null);
              setShowCreateForm((open) => !open);
              createMutation.reset();
            }}
          >
            <Plus className="size-3.5" aria-hidden="true" />
            <span>{showCreateForm ? "Close form" : "New lead"}</span>
          </Button>
        </div>
      </div>

      <LeadFeedbackBanner message={feedback} onDismiss={clearFeedback} />

      <DuplicateCandidatesAlert
        candidates={createdDuplicates}
        workspaceId={workspaceId}
        title="Created lead matches existing workspace records"
      />

      {actionError ? (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
        >
          {actionError}
        </div>
      ) : null}

      {showCreateForm && user && accessToken ? (
        <Card>
          <CardHeader>
            <CardTitle>Create new lead</CardTitle>
            <CardDescription>
              Email and phone are normalized within this workspace to surface potential duplicate
              candidates.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <LeadForm
              workspaceId={workspaceId}
              accessToken={accessToken}
              currentUserId={user.id}
              canAssign={canAssign}
              members={members}
              isSubmitting={createMutation.isPending}
              serverError={
                createMutation.error instanceof ApiClientError
                  ? createMutation.error
                  : createMutation.error
                    ? "Unable to create lead."
                    : null
              }
              submitLabel="Create lead"
              onCancel={() => setShowCreateForm(false)}
              onSubmitValues={(values) => {
                setFeedback(null);
                setCreatedDuplicates([]);
                createMutation.mutate({
                  ...values,
                  status: values.status === "converted" ? "new" : values.status,
                });
              }}
            />
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader className="pb-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                setPage(1);
                setSearchTerm(searchInput.trim());
              }}
              className="flex w-full max-w-md items-end gap-2"
            >
              <div className="flex-1 space-y-1">
                <Label htmlFor="lead-search">Search leads</Label>
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    id="lead-search"
                    value={searchInput}
                    onChange={(event) => setSearchInput(event.target.value)}
                    placeholder="Name, email, phone, company, title..."
                    className="pl-9"
                  />
                </div>
              </div>
              <Button type="submit" variant="outline" size="sm" className="h-9">
                Search
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-2">
              <div className="space-y-1">
                <Label htmlFor="lead-sort-by">Sort by</Label>
                <Select
                  id="lead-sort-by"
                  value={sortBy}
                  onChange={(event) => {
                    setPage(1);
                    setSortBy(event.target.value as LeadSortField);
                  }}
                  className="h-9 w-36 text-xs"
                >
                  <option value="created_at">Created date</option>
                  <option value="updated_at">Updated date</option>
                  <option value="full_name">Name</option>
                  <option value="company_name">Company</option>
                  <option value="status">Status</option>
                  <option value="source">Source</option>
                </Select>
              </div>

              <div className="space-y-1">
                <Label htmlFor="lead-sort-dir">Direction</Label>
                <Select
                  id="lead-sort-dir"
                  value={sortDir}
                  onChange={(event) => {
                    setPage(1);
                    setSortDir(event.target.value as SortDirection);
                  }}
                  className="h-9 w-28 text-xs"
                >
                  <option value="desc">Descending</option>
                  <option value="asc">Ascending</option>
                </Select>
              </div>

              {hasActiveFilters ? (
                <Button type="button" variant="ghost" size="sm" onClick={resetFilters}>
                  Reset filters
                </Button>
              ) : null}
            </div>
          </div>

          <div className="grid gap-3 pt-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="space-y-1">
              <Label htmlFor="filter-status">Status</Label>
              <Select
                id="filter-status"
                value={statusFilter}
                onChange={(event) => {
                  setPage(1);
                  setStatusFilter(event.target.value as LeadStatus | "");
                }}
                className="h-9 text-xs"
              >
                <option value="">All statuses</option>
                {LEAD_STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="filter-source">Source</Label>
              <Select
                id="filter-source"
                value={sourceFilter}
                onChange={(event) => {
                  setPage(1);
                  setSourceFilter(event.target.value as LeadSource | "");
                }}
                className="h-9 text-xs"
              >
                <option value="">All sources</option>
                {LEAD_SOURCE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="filter-owner">Owner</Label>
              <Select
                id="filter-owner"
                value={ownerFilter}
                onChange={(event) => {
                  setPage(1);
                  setOwnerFilter(event.target.value);
                }}
                className="h-9 text-xs"
              >
                <option value="">All owners</option>
                <option value="__unassigned__">Unassigned</option>
                {members
                  .filter((member) => member.status === "active")
                  .map((member) => (
                    <option key={member.user_id} value={member.user_id}>
                      {member.display_name || member.user_id}
                    </option>
                  ))}
              </Select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="filter-created-from">Created from</Label>
              <Input
                id="filter-created-from"
                type="date"
                value={createdFrom}
                onChange={(event) => {
                  setPage(1);
                  setCreatedFrom(event.target.value);
                }}
                className="h-9 text-xs"
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="filter-created-to">Created to</Label>
              <Input
                id="filter-created-to"
                type="date"
                value={createdTo}
                onChange={(event) => {
                  setPage(1);
                  setCreatedTo(event.target.value);
                }}
                className="h-9 text-xs"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(event) => {
                  setPage(1);
                  setIncludeArchived(event.target.checked);
                }}
                className="size-3.5 rounded border-input"
              />
              <span>Include archived leads</span>
            </label>

            {listData ? (
              <span className="text-xs text-muted-foreground">
                {listData.total} {listData.total === 1 ? "lead" : "leads"}
              </span>
            ) : null}
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {leadsQuery.isLoading ? (
            <div className="space-y-2" aria-busy="true" aria-label="Loading leads">
              {[0, 1, 2].map((idx) => (
                <div key={idx} className="h-14 animate-pulse rounded-lg bg-muted" />
              ))}
            </div>
          ) : leadsQuery.isError ? (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-900"
            >
              {leadsQuery.error instanceof ApiClientError
                ? leadsQuery.error.message
                : "Failed to load leads from API."}
            </div>
          ) : leads.length === 0 ? (
            <div className="space-y-3 rounded-lg border border-dashed border-border p-8 text-center">
              <p className="text-sm font-medium text-foreground">
                {hasActiveFilters
                  ? "No leads match the current filters"
                  : "No leads in this workspace yet"}
              </p>
              <p className="text-xs text-muted-foreground">
                {hasActiveFilters
                  ? "Adjust search or date/status filters to inspect other records."
                  : "Create your first lead to start tracking prospects in this workspace."}
              </p>
              <div className="flex justify-center gap-2">
                {hasActiveFilters ? (
                  <Button type="button" variant="outline" size="sm" onClick={resetFilters}>
                    Clear filters
                  </Button>
                ) : (
                  <Button type="button" size="sm" onClick={() => setShowCreateForm(true)}>
                    <Plus className="size-3.5" aria-hidden="true" />
                    <span>Create lead</span>
                  </Button>
                )}
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => handleSortHeader("full_name")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        <span>Lead</span>
                        <ArrowDownUp className="size-3" aria-hidden="true" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => handleSortHeader("company_name")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        <span>Company</span>
                        <ArrowDownUp className="size-3" aria-hidden="true" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-medium">Contact</th>
                    <th className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => handleSortHeader("status")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        <span>Status</span>
                        <ArrowDownUp className="size-3" aria-hidden="true" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => handleSortHeader("source")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        <span>Source</span>
                        <ArrowDownUp className="size-3" aria-hidden="true" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-medium">Owner</th>
                    <th className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => handleSortHeader("created_at")}
                        className="inline-flex items-center gap-1 hover:text-foreground"
                      >
                        <span>Created</span>
                        <ArrowDownUp className="size-3" aria-hidden="true" />
                      </button>
                    </th>
                    <th className="px-4 py-3 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {leads.map((lead) => {
                    const isArchived = Boolean(lead.archived_at);

                    return (
                      <tr key={lead.id} className={isArchived ? "bg-muted/30 opacity-75" : ""}>
                        <td className="px-4 py-3">
                          <Link
                            href={`/workspaces/${workspaceId}/leads/${lead.id}`}
                            className="font-medium text-foreground hover:underline"
                          >
                            {lead.full_name}
                          </Link>
                          {lead.job_title ? (
                            <p className="text-xs text-muted-foreground">{lead.job_title}</p>
                          ) : null}
                          {isArchived ? <Badge variant="neutral">Archived</Badge> : null}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {lead.company_name || "—"}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div className="space-y-0.5">
                            <p className="font-mono text-foreground">{lead.email || "—"}</p>
                            {lead.phone ? (
                              <p className="text-muted-foreground">{lead.phone}</p>
                            ) : null}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant={leadStatusBadgeVariant(lead.status)}>
                            {leadStatusLabel(lead.status)}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {leadSourceLabel(lead.source)}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {lead.assigned_to_display_name ||
                            (lead.assigned_to ? `${lead.assigned_to.slice(0, 8)}…` : "Unassigned")}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {new Date(lead.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Link
                            href={`/workspaces/${workspaceId}/leads/${lead.id}`}
                            className="inline-flex h-7 items-center gap-1 rounded-md border border-border px-2.5 text-xs font-medium hover:bg-muted"
                          >
                            <span>View</span>
                            <ExternalLink className="size-3" aria-hidden="true" />
                          </Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {listData && listData.total > 0 ? (
            <div className="flex flex-col gap-3 pt-1 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2 text-muted-foreground">
                <span>
                  Page {listData.page} of {Math.max(listData.total_pages, 1)}
                </span>
                <Label htmlFor="lead-page-size" className="sr-only">
                  Rows per page
                </Label>
                <Select
                  id="lead-page-size"
                  aria-label="Rows per page"
                  value={String(pageSize)}
                  onChange={(event) => {
                    setPage(1);
                    setPageSize(Number(event.target.value));
                  }}
                  className="h-8 w-24 text-xs"
                >
                  <option value="10">10 / page</option>
                  <option value="25">25 / page</option>
                  <option value="50">50 / page</option>
                </Select>
              </div>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={listData.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft className="size-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={listData.page >= listData.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  <span>Next</span>
                  <ChevronRight className="size-3.5" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}

function WorkspaceLeadsRouteBoundary() {
  const params = useParams<{ workspaceId: string }>();
  return <LeadsListContent key={params.workspaceId} workspaceId={params.workspaceId} />;
}

export default function WorkspaceLeadsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Loading leads...</p>}>
      <WorkspaceLeadsRouteBoundary />
    </Suspense>
  );
}
