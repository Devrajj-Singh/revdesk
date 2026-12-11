"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Settings, Users } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, Suspense } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import {
  ApiClientError,
  fetchMe,
  fetchWorkspaceDetail,
  updateMyProfile,
  updateWorkspace,
} from "@/lib/api-client";

const workspaceSettingsSchema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(120),
  default_currency: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{3}$/, "Use a 3-letter ISO currency code"),
});

const profileSchema = z.object({
  display_name: z.string().trim().max(120),
});

type WorkspaceSettingsValues = z.infer<typeof workspaceSettingsSchema>;
type ProfileValues = z.infer<typeof profileSchema>;

function WorkspaceSettingsContent() {
  const router = useRouter();
  const params = useParams<{ workspaceId: string }>();
  const workspaceId = params.workspaceId;
  const queryClient = useQueryClient();
  const { accessToken, user } = useSupabaseSession();

  const [wsMessage, setWsMessage] = useState<string | null>(null);
  const [wsError, setWsError] = useState<string | null>(null);
  const [profileMessage, setProfileMessage] = useState<string | null>(null);

  const workspaceQuery = useQuery({
    queryKey: ["workspace", workspaceId, user?.id],
    queryFn: () => fetchWorkspaceDetail(accessToken!, workspaceId),
    enabled: Boolean(accessToken && workspaceId),
  });

  const meQuery = useQuery({
    queryKey: ["me", user?.id],
    queryFn: () => fetchMe(accessToken!),
    enabled: Boolean(accessToken),
  });

  useEffect(() => {
    if (workspaceQuery.error instanceof ApiClientError && workspaceQuery.error.status === 403) {
      router.replace("/forbidden");
    }
  }, [router, workspaceQuery.error]);

  const wsForm = useForm<WorkspaceSettingsValues>({
    resolver: zodResolver(workspaceSettingsSchema),
    values: workspaceQuery.data
      ? {
          name: workspaceQuery.data.name,
          default_currency: workspaceQuery.data.default_currency,
        }
      : { name: "", default_currency: "USD" },
  });

  const profileForm = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    values: {
      display_name: meQuery.data?.profile.display_name ?? "",
    },
  });

  const wsMutation = useMutation({
    mutationFn: (values: WorkspaceSettingsValues) =>
      updateWorkspace(accessToken!, workspaceId, values),
    onSuccess: (updated) => {
      setWsError(null);
      setWsMessage("Workspace settings saved.");
      queryClient.setQueryData(["workspace", workspaceId, user?.id], updated);
      void queryClient.invalidateQueries({ queryKey: ["workspaces", user?.id] });
      void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
    },
    onError: (error) => {
      setWsMessage(null);
      setWsError(error instanceof ApiClientError ? error.message : "Update failed.");
    },
  });

  const profileMutation = useMutation({
    mutationFn: (values: ProfileValues) =>
      updateMyProfile(accessToken!, {
        display_name: values.display_name.trim() || null,
      }),
    onSuccess: () => {
      setProfileMessage("Profile updated.");
      void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
    },
  });

  if (workspaceQuery.isLoading) {
    return <p className="text-sm text-muted-foreground">Loading workspace settings...</p>;
  }

  const workspace = workspaceQuery.data;
  if (!workspace) {
    return null;
  }

  const canEditWorkspace = workspace.role === "owner" || workspace.role === "admin";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{workspace.name}</h1>
            <Badge variant="info">{workspace.role}</Badge>
          </div>
          <p className="font-mono text-xs text-muted-foreground">
            /{workspace.slug} · ID {workspace.id}
          </p>
        </div>

        <div className="flex gap-2">
          <Link
            href={`/workspaces/${workspaceId}/members`}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
          >
            <Users className="size-3.5" aria-hidden="true" />
            <span>Team &amp; Invitations</span>
          </Link>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Settings className="size-4 text-muted-foreground" aria-hidden="true" />
              <CardTitle>Workspace Settings</CardTitle>
            </div>
            <CardDescription>
              {canEditWorkspace
                ? "Owners and admins can update workspace display details."
                : "Read-only view. Only workspace owners and admins can edit settings."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {wsMessage ? (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                {wsMessage}
              </div>
            ) : null}
            {wsError ? (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
              >
                {wsError}
              </div>
            ) : null}

            <form
              onSubmit={wsForm.handleSubmit((values) => wsMutation.mutate(values))}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="settings-name">Workspace name</Label>
                <Input
                  id="settings-name"
                  disabled={!canEditWorkspace}
                  {...wsForm.register("name")}
                />
                {wsForm.formState.errors.name ? (
                  <p className="text-xs text-red-700">{wsForm.formState.errors.name.message}</p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="settings-currency">Default currency</Label>
                <Input
                  id="settings-currency"
                  maxLength={3}
                  disabled={!canEditWorkspace}
                  {...wsForm.register("default_currency")}
                />
                {wsForm.formState.errors.default_currency ? (
                  <p className="text-xs text-red-700">
                    {wsForm.formState.errors.default_currency.message}
                  </p>
                ) : null}
              </div>

              {canEditWorkspace ? (
                <Button type="submit" disabled={wsMutation.isPending}>
                  {wsMutation.isPending ? "Saving..." : "Save workspace settings"}
                </Button>
              ) : null}
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Your Profile</CardTitle>
            <CardDescription>
              Synced to <code className="font-mono text-xs">public.profiles</code> by your verified
              Supabase Auth UUID.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {profileMessage ? (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                {profileMessage}
              </div>
            ) : null}

            <form
              onSubmit={profileForm.handleSubmit((values) => profileMutation.mutate(values))}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="profile-email">Verified email</Label>
                <Input id="profile-email" value={meQuery.data?.email ?? ""} disabled />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="profile-name">Display name</Label>
                <Input id="profile-name" {...profileForm.register("display_name")} />
              </div>

              <Button type="submit" variant="outline" disabled={profileMutation.isPending}>
                {profileMutation.isPending ? "Updating..." : "Update profile"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function WorkspaceSettingsPage() {
  return (
    <Suspense
      fallback={<p className="text-sm text-muted-foreground">Loading workspace settings...</p>}
    >
      <WorkspaceSettingsContent />
    </Suspense>
  );
}
