"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Building2, MailCheck, Plus, Settings, Users } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthConfigNotice } from "@/features/auth/auth-config-notice";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { setStoredWorkspaceId } from "@/features/workspaces/workspace-storage";
import {
  acceptInvitationById,
  ApiClientError,
  createWorkspace,
  fetchMe,
  fetchPendingInvitations,
} from "@/lib/api-client";

const createWorkspaceSchema = z.object({
  name: z.string().trim().min(2, "Workspace name must be at least 2 characters").max(120),
  slug: z
    .string()
    .trim()
    .toLowerCase()
    .regex(
      /^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$/,
      "Slug must be 3-50 lowercase letters, numbers, or hyphens",
    ),
  default_currency: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{3}$/, "Use a 3-letter ISO currency code (e.g. USD)"),
});

type CreateWorkspaceValues = z.infer<typeof createWorkspaceSchema>;

function slugifyName(name: string): string {
  return name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 50);
}

export default function WorkspacesPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { configured, loading, user, accessToken } = useSupabaseSession();
  const [serverError, setServerError] = useState<string | null>(null);
  const [inviteError, setInviteError] = useState<string | null>(null);

  const meQuery = useQuery({
    queryKey: ["me", user?.id],
    queryFn: () => fetchMe(accessToken!),
    enabled: Boolean(accessToken),
  });

  const isEmailVerified =
    meQuery.data?.email_verification_status === "verified" && meQuery.data.email_verified;

  const pendingInvitesQuery = useQuery({
    queryKey: ["pending-invitations", user?.id],
    queryFn: () => fetchPendingInvitations(accessToken!),
    enabled: Boolean(accessToken && isEmailVerified),
  });

  const acceptInviteMutation = useMutation({
    mutationFn: (invitationId: string) => acceptInvitationById(accessToken!, invitationId),
    onSuccess: (accepted) => {
      setInviteError(null);
      setStoredWorkspaceId(accepted.workspace_id);
      void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
      void queryClient.invalidateQueries({ queryKey: ["workspaces", user?.id] });
      void queryClient.invalidateQueries({ queryKey: ["pending-invitations", user?.id] });
      router.push(`/workspaces/${accepted.workspace_id}/members`);
    },
    onError: (error) => {
      setInviteError(
        error instanceof ApiClientError ? error.message : "Unable to accept invitation.",
      );
    },
  });

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<CreateWorkspaceValues>({
    resolver: zodResolver(createWorkspaceSchema),
    defaultValues: {
      name: "",
      slug: "",
      default_currency: "USD",
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: CreateWorkspaceValues) => createWorkspace(accessToken!, values),
    onSuccess: (created) => {
      setStoredWorkspaceId(created.id);
      void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
      void queryClient.invalidateQueries({ queryKey: ["workspaces", user?.id] });
      router.push(`/workspaces/${created.id}/members`);
    },
    onError: (error) => {
      if (error instanceof ApiClientError) {
        setServerError(error.message);
        return;
      }
      setServerError("Unable to create workspace.");
    },
  });

  const onSubmit = (values: CreateWorkspaceValues) => {
    setServerError(null);
    createMutation.mutate(values);
  };

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading session...</p>;
  }

  if (!configured) {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        <AuthConfigNotice />
      </div>
    );
  }

  if (!user || !accessToken) {
    return (
      <Card className="mx-auto max-w-md">
        <CardHeader>
          <CardTitle>Sign in required</CardTitle>
          <CardDescription>Authenticate to view or create your RevDesk workspaces.</CardDescription>
        </CardHeader>
        <CardContent>
          <Link
            href="/auth/sign-in?next=/workspaces"
            className="inline-flex h-8 items-center rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground"
          >
            Sign in
          </Link>
        </CardContent>
      </Card>
    );
  }

  const workspaces = meQuery.data?.workspaces ?? [];
  const pendingInvitations = pendingInvitesQuery.data ?? [];

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Workspaces</h1>
          <p className="text-sm text-muted-foreground">
            Select an active organization workspace or create a new isolated tenant.
          </p>
        </div>
        {meQuery.data ? (
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant={
                meQuery.data.email_verification_status === "verified" && meQuery.data.email_verified
                  ? "success"
                  : meQuery.data.email_verification_status === "unavailable"
                    ? "neutral"
                    : "warning"
              }
            >
              {meQuery.data.email_verification_status === "verified" && meQuery.data.email_verified
                ? "Email verified"
                : meQuery.data.email_verification_status === "unavailable"
                  ? "Email verification unavailable"
                  : "Email unverified"}
            </Badge>
            {meQuery.data.email_verification_status === "unverified" ? (
              <Link
                href={`/auth/verify-email${user.email ? `?email=${encodeURIComponent(user.email)}` : ""}`}
                className="text-xs font-medium underline underline-offset-4"
              >
                Verify email
              </Link>
            ) : null}
          </div>
        ) : null}
      </div>

      {pendingInvitations.length > 0 ? (
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <MailCheck className="size-4 text-muted-foreground" aria-hidden="true" />
              <CardTitle>Pending Workspace Invitations</CardTitle>
            </div>
            <CardDescription>
              Accept an invitation issued to your verified email ({meQuery.data?.email}).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {inviteError ? (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
              >
                {inviteError}
              </div>
            ) : null}
            <div className="divide-y divide-border rounded-lg border border-border">
              {pendingInvitations.map((inv) => (
                <div
                  key={inv.id}
                  className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Building2 className="size-4 text-muted-foreground" aria-hidden="true" />
                      <span className="font-semibold">{inv.workspace_name}</span>
                      <Badge variant="info">{inv.role}</Badge>
                    </div>
                    <p className="font-mono text-xs text-muted-foreground">
                      /{inv.workspace_slug} · Expires {new Date(inv.expires_at).toLocaleString()}
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    disabled={acceptInviteMutation.isPending}
                    onClick={() => {
                      setInviteError(null);
                      acceptInviteMutation.mutate(inv.id);
                    }}
                  >
                    {acceptInviteMutation.isPending ? "Accepting..." : "Accept invitation"}
                  </Button>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">
            Your Active Workspaces
          </h2>

          {meQuery.isLoading ? (
            <Card>
              <CardContent className="p-6 text-sm text-muted-foreground">
                Loading workspaces from FastAPI...
              </CardContent>
            </Card>
          ) : meQuery.isError ? (
            <Card>
              <CardContent className="p-6 text-sm text-red-700">
                {meQuery.error instanceof ApiClientError
                  ? meQuery.error.message
                  : "Failed to load workspaces from the API."}
              </CardContent>
            </Card>
          ) : workspaces.length === 0 ? (
            <Card>
              <CardContent className="p-6 text-sm text-muted-foreground">
                You do not belong to any active workspace yet. Create your first workspace using the
                onboarding form, or open an invitation link from a teammate.
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {workspaces.map((ws) => (
                <Card key={ws.workspace_id}>
                  <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Building2 className="size-4 text-muted-foreground" aria-hidden="true" />
                        <span className="font-semibold">{ws.workspace_name}</span>
                        <Badge variant="info">{ws.role}</Badge>
                      </div>
                      <p className="font-mono text-xs text-muted-foreground">
                        /{ws.workspace_slug} · {ws.default_currency}
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <Link
                        href={`/workspaces/${ws.workspace_id}/leads`}
                        onClick={() => setStoredWorkspaceId(ws.workspace_id)}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                      >
                        <span>Leads</span>
                        <ArrowRight className="size-3" aria-hidden="true" />
                      </Link>
                      <Link
                        href={`/workspaces/${ws.workspace_id}/members`}
                        onClick={() => setStoredWorkspaceId(ws.workspace_id)}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
                      >
                        <Users className="size-3.5" aria-hidden="true" />
                        <span>Members</span>
                      </Link>
                      <Link
                        href={`/workspaces/${ws.workspace_id}/settings`}
                        onClick={() => setStoredWorkspaceId(ws.workspace_id)}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
                      >
                        <Settings className="size-3.5" aria-hidden="true" />
                        <span>Settings</span>
                      </Link>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-2">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Plus className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Create workspace</CardTitle>
              </div>
              <CardDescription>
                Provision an isolated tenant workspace with you as its owner.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {serverError ? (
                <div
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
                >
                  {serverError}
                </div>
              ) : null}

              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div className="space-y-1.5">
                  <Label htmlFor="ws-name">Workspace name</Label>
                  <Input
                    id="ws-name"
                    placeholder="Northstar Advisory"
                    aria-invalid={Boolean(errors.name)}
                    {...register("name", {
                      onChange: (event) => {
                        const slugSuggestion = slugifyName(String(event.target.value ?? ""));
                        setValue("slug", slugSuggestion, { shouldValidate: false });
                      },
                    })}
                  />
                  {errors.name ? (
                    <p className="text-xs text-red-700">{errors.name.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="ws-slug">Workspace slug</Label>
                  <Input
                    id="ws-slug"
                    placeholder="northstar-advisory"
                    aria-invalid={Boolean(errors.slug)}
                    {...register("slug")}
                  />
                  {errors.slug ? (
                    <p className="text-xs text-red-700">{errors.slug.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="ws-currency">Default currency</Label>
                  <Input
                    id="ws-currency"
                    maxLength={3}
                    placeholder="USD"
                    aria-invalid={Boolean(errors.default_currency)}
                    {...register("default_currency")}
                  />
                  {errors.default_currency ? (
                    <p className="text-xs text-red-700">{errors.default_currency.message}</p>
                  ) : null}
                </div>

                <Button type="submit" className="w-full" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Creating workspace..." : "Create workspace"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
