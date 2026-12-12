"use client";

import { useQuery } from "@tanstack/react-query";
import { Building2 } from "lucide-react";
import { useParams, usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo } from "react";

import { Select } from "@/components/ui/select";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import {
  getStoredWorkspaceId,
  setStoredWorkspaceId,
} from "@/features/workspaces/workspace-storage";
import { fetchWorkspaces } from "@/lib/api-client";

export function WorkspaceSelector() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useParams<{ workspaceId?: string }>();
  const { accessToken, user } = useSupabaseSession();

  const workspacesQuery = useQuery({
    queryKey: ["workspaces", user?.id],
    queryFn: () => fetchWorkspaces(accessToken!),
    enabled: Boolean(accessToken),
  });

  const workspaces = useMemo(() => workspacesQuery.data ?? [], [workspacesQuery.data]);
  const routeWorkspaceId = typeof params.workspaceId === "string" ? params.workspaceId : null;
  const storedWorkspaceId = getStoredWorkspaceId();

  const activeWorkspaceId =
    workspaces.find((ws) => ws.workspace_id === routeWorkspaceId)?.workspace_id ??
    workspaces.find((ws) => ws.workspace_id === storedWorkspaceId)?.workspace_id ??
    workspaces[0]?.workspace_id ??
    "";

  useEffect(() => {
    if (routeWorkspaceId && workspaces.some((ws) => ws.workspace_id === routeWorkspaceId)) {
      setStoredWorkspaceId(routeWorkspaceId);
    }
  }, [routeWorkspaceId, workspaces]);

  if (!accessToken || workspacesQuery.isLoading || workspaces.length === 0) {
    return null;
  }

  const handleSelect = (nextWorkspaceId: string) => {
    if (!nextWorkspaceId) {
      return;
    }
    setStoredWorkspaceId(nextWorkspaceId);
    if (pathname.includes("/leads")) {
      router.push(`/workspaces/${nextWorkspaceId}/leads`);
      return;
    }
    if (pathname.includes("/members")) {
      router.push(`/workspaces/${nextWorkspaceId}/members`);
      return;
    }
    router.push(`/workspaces/${nextWorkspaceId}/settings`);
  };

  return (
    <div className="flex items-center gap-2">
      <Building2 className="size-3.5 text-muted-foreground" aria-hidden="true" />
      <label htmlFor="workspace-switcher" className="sr-only">
        Active workspace
      </label>
      <Select
        id="workspace-switcher"
        aria-label="Active workspace"
        value={activeWorkspaceId}
        onChange={(event) => handleSelect(event.target.value)}
        className="h-8 w-44 text-xs"
      >
        {workspaces.map((ws) => (
          <option key={ws.workspace_id} value={ws.workspace_id}>
            {ws.workspace_name} ({ws.role})
          </option>
        ))}
      </Select>
    </div>
  );
}
