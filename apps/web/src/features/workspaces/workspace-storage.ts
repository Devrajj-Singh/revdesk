const SELECTED_WORKSPACE_KEY = "revdesk.selected_workspace_id";

export function getStoredWorkspaceId(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage.getItem(SELECTED_WORKSPACE_KEY);
}

export function setStoredWorkspaceId(workspaceId: string): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(SELECTED_WORKSPACE_KEY, workspaceId);
}

export function clearStoredWorkspaceId(): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(SELECTED_WORKSPACE_KEY);
}
