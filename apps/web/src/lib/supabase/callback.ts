import { sanitizeRedirectPath } from "./proxy.ts";

export interface AuthUrlFragmentParams {
  accessToken: string | null;
  type: string | null;
  error: string | null;
  errorCode: string | null;
  errorDescription: string | null;
}

export type FragmentResolution =
  | { action: "none" }
  | {
      action: "error";
      targetPath: string;
      errorCode: string | null;
      reason: string;
    }
  | {
      action: "redirect_after_session";
      type: "invite" | "recovery";
      targetPath: string;
    };

export function parseAuthFragmentParams(hash: string): AuthUrlFragmentParams {
  const cleaned = hash.startsWith("#") ? hash.slice(1) : hash;
  const params = new URLSearchParams(cleaned);
  return {
    accessToken: params.get("access_token"),
    type: params.get("type"),
    error: params.get("error"),
    errorCode: params.get("error_code"),
    errorDescription: params.get("error_description"),
  };
}

export function buildAuthErrorPath(options: {
  reason?: string | null;
  errorCode?: string | null;
  nextPath?: string | null;
}): string {
  const params = new URLSearchParams();
  const reason = options.reason?.trim() || "Authentication could not be completed.";
  params.set("reason", reason);
  if (options.errorCode?.trim()) {
    params.set("error_code", options.errorCode.trim());
  }
  if (options.nextPath) {
    const safeNext = sanitizeRedirectPath(options.nextPath, "");
    if (safeNext) {
      params.set("next", safeNext);
    }
  }
  return `/auth/error?${params.toString()}`;
}

export function appendSetupPasswordParam(nextPath: string, type: string | null): string {
  const safePath = sanitizeRedirectPath(nextPath, "/workspaces");
  if (type !== "invite") {
    return safePath;
  }
  const url = new URL(safePath, "https://revdesk.local");
  if (url.pathname === "/invitations/accept" && !url.searchParams.has("setup")) {
    url.searchParams.set("setup", "password");
  }
  return `${url.pathname}${url.search}`;
}

export function resolveFragmentAuthAction(options: {
  pathname: string;
  search?: string;
  hash: string;
}): FragmentResolution {
  const parsed = parseAuthFragmentParams(options.hash);
  if (parsed.error || parsed.errorCode || parsed.errorDescription) {
    const currentPathWithQuery = `${options.pathname}${options.search ?? ""}`;
    const safeNext =
      options.pathname === "/invitations/accept"
        ? sanitizeRedirectPath(currentPathWithQuery, "/workspaces")
        : null;
    const reason =
      parsed.errorDescription || parsed.error || "Email link is invalid or has expired.";
    return {
      action: "error",
      errorCode: parsed.errorCode,
      reason,
      targetPath: buildAuthErrorPath({
        reason,
        errorCode: parsed.errorCode,
        nextPath: safeNext,
      }),
    };
  }

  if (
    parsed.accessToken &&
    parsed.type === "invite" &&
    options.pathname !== "/invitations/accept"
  ) {
    return {
      action: "redirect_after_session",
      type: "invite",
      targetPath: "/invitations/accept?setup=password",
    };
  }

  if (
    parsed.accessToken &&
    parsed.type === "recovery" &&
    options.pathname !== "/auth/reset-password"
  ) {
    return {
      action: "redirect_after_session",
      type: "recovery",
      targetPath: "/auth/reset-password",
    };
  }

  return { action: "none" };
}
