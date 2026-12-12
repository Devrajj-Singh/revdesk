"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Building2, CheckCircle2, KeyRound, MailCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, useSyncExternalStore } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthConfigNotice } from "@/features/auth/auth-config-notice";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import {
  clearStoredWorkspaceId,
  setStoredWorkspaceId,
} from "@/features/workspaces/workspace-storage";
import {
  acceptInvitation,
  acceptInvitationById,
  ApiClientError,
  fetchMe,
  fetchPendingInvitations,
} from "@/lib/api-client";
import { parseAuthFragmentParams } from "@/lib/supabase/callback";
import { createBrowserSupabaseClient } from "@/lib/supabase/client";

let capturedInitialHash: string | null = null;

function subscribeToHash(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") {
    return () => {};
  }
  window.addEventListener("hashchange", onStoreChange);
  return () => window.removeEventListener("hashchange", onStoreChange);
}

function getHashSnapshot(): string {
  if (typeof window === "undefined") {
    return "";
  }
  if (!capturedInitialHash && window.location.hash) {
    capturedInitialHash = window.location.hash;
  }
  return capturedInitialHash ?? "";
}

function getServerHashSnapshot(): string {
  return "";
}

function AcceptInvitationContent() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") ?? "";
  const setupParam = searchParams.get("setup");
  const initialHash = useSyncExternalStore(subscribeToHash, getHashSnapshot, getServerHashSnapshot);
  const parsedHash = parseAuthFragmentParams(initialHash);

  const [token, setToken] = useState(initialToken);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [acceptedWorkspaceId, setAcceptedWorkspaceId] = useState<string | null>(null);
  const [alreadyAcceptedNote, setAlreadyAcceptedNote] = useState<string | null>(null);

  const inviteSetupActive = setupParam === "password" || parsedHash.type === "invite";
  const fragmentError =
    parsedHash.error || parsedHash.errorCode || parsedHash.errorDescription
      ? {
          code: parsedHash.errorCode,
          reason:
            parsedHash.errorDescription ||
            parsedHash.error ||
            "Email link is invalid or has expired.",
        }
      : null;
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordStatus, setPasswordStatus] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [savingPassword, setSavingPassword] = useState(false);

  const { configured, loading, user, accessToken } = useSupabaseSession();

  const meQuery = useQuery({
    queryKey: ["me", user?.id],
    queryFn: () => fetchMe(accessToken!),
    enabled: Boolean(accessToken),
  });

  const isVerified =
    meQuery.data?.email_verification_status === "verified" && meQuery.data.email_verified;

  const pendingQuery = useQuery({
    queryKey: ["pending-invitations", user?.id],
    queryFn: () => fetchPendingInvitations(accessToken!),
    enabled: Boolean(accessToken && isVerified),
  });

  const handleSuccess = (workspaceId: string) => {
    setErrorMessage(null);
    setErrorCode(null);
    setAlreadyAcceptedNote(null);
    setStoredWorkspaceId(workspaceId);
    setAcceptedWorkspaceId(workspaceId);
    void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
    void queryClient.invalidateQueries({ queryKey: ["workspaces", user?.id] });
    void queryClient.invalidateQueries({ queryKey: ["pending-invitations", user?.id] });
    setTimeout(() => {
      router.push(`/workspaces/${workspaceId}/members`);
    }, 800);
  };

  const handleAcceptError = (error: unknown) => {
    if (error instanceof ApiClientError) {
      if (
        error.code === "invitation_already_accepted" ||
        error.code === "already_workspace_member"
      ) {
        setErrorMessage(null);
        setErrorCode(error.code);
        setAlreadyAcceptedNote(error.message);
        void queryClient.invalidateQueries({ queryKey: ["me", user?.id] });
        void queryClient.invalidateQueries({ queryKey: ["pending-invitations", user?.id] });
        return;
      }
      setErrorCode(error.code);
      setErrorMessage(error.message);
      return;
    }
    setErrorCode(null);
    setErrorMessage("Unable to accept invitation.");
  };

  const acceptByTokenMutation = useMutation({
    mutationFn: () => acceptInvitation(accessToken!, token.trim()),
    onSuccess: (result) => handleSuccess(result.workspace_id),
    onError: handleAcceptError,
  });

  const acceptByIdMutation = useMutation({
    mutationFn: (invitationId: string) => acceptInvitationById(accessToken!, invitationId),
    onSuccess: (result) => handleSuccess(result.workspace_id),
    onError: handleAcceptError,
  });

  const handlePasswordSetup = async () => {
    setPasswordError(null);
    setPasswordStatus(null);
    if (newPassword.length < 8) {
      setPasswordError("Password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("Passwords do not match.");
      return;
    }

    setSavingPassword(true);
    try {
      const supabase = createBrowserSupabaseClient();
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      if (error) {
        setPasswordError(error.message);
        return;
      }
      setPasswordStatus("Password saved. You can sign in with this password going forward.");
      setNewPassword("");
      setConfirmPassword("");
    } finally {
      setSavingPassword(false);
    }
  };

  const handleSwitchAccount = async () => {
    clearStoredWorkspaceId();
    if (configured) {
      await createBrowserSupabaseClient().auth.signOut();
    }
    router.push(`/auth/sign-in?next=${encodeURIComponent(nextParam)}`);
    router.refresh();
  };

  const nextParam = token
    ? `/invitations/accept?token=${encodeURIComponent(token)}`
    : "/invitations/accept";
  const pendingInvitations = pendingQuery.data ?? [];

  return (
    <div className="mx-auto max-w-lg space-y-6">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <MailCheck className="size-4 text-muted-foreground" aria-hidden="true" />
            <CardTitle>Accept workspace invitation</CardTitle>
          </div>
          <CardDescription>
            Your authenticated, server-verified email must match the invited address.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!configured ? <AuthConfigNotice /> : null}

          {fragmentError ? (
            <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
              <div className="flex items-center gap-1.5 font-medium">
                <AlertCircle className="size-3.5 shrink-0" aria-hidden="true" />
                <span>
                  {fragmentError.code === "otp_expired"
                    ? "Email invitation link expired or already used"
                    : "Email callback reported an error"}
                </span>
              </div>
              <p>{fragmentError.reason}</p>
              <p className="text-amber-900">
                Single-use Supabase links expire after first open. If your account is already
                created, sign in or set a password below to accept your pending workspace
                invitation.
              </p>
            </div>
          ) : null}

          {!loading && configured && (!user || !accessToken) ? (
            <div className="space-y-3 rounded-lg border border-border bg-muted/40 p-4 text-xs">
              <p className="text-muted-foreground">
                Sign in with your invited email address (or set your password via recovery) to
                accept this workspace invitation.
              </p>
              <div className="flex flex-wrap gap-2">
                <Link
                  href={`/auth/sign-in?next=${encodeURIComponent(nextParam)}`}
                  className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
                >
                  Sign in
                </Link>
                <Link
                  href={`/auth/forgot-password?next=${encodeURIComponent(nextParam)}`}
                  className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
                >
                  Set / reset password
                </Link>
                <Link
                  href={`/auth/sign-up?next=${encodeURIComponent(nextParam)}`}
                  className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
                >
                  Create account
                </Link>
              </div>
            </div>
          ) : null}

          {acceptedWorkspaceId ? (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
              <span>Invitation accepted. Redirecting to your workspace...</span>
            </div>
          ) : null}

          {alreadyAcceptedNote ? (
            <div className="space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <p className="font-medium">{alreadyAcceptedNote}</p>
              <Link
                href="/workspaces"
                className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
              >
                Open Workspaces
              </Link>
            </div>
          ) : null}

          {errorMessage ? (
            <div
              role="alert"
              className="space-y-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
            >
              <p>{errorMessage}</p>
              {errorCode === "invitation_expired" ? (
                <p className="text-red-800">
                  Expired invitations cannot be reused. Ask a workspace owner or admin to click
                  Resend on their Team page to send a fresh invitation.
                </p>
              ) : null}
              {errorCode === "invitation_email_mismatch" ||
              errorCode === "email_verification_mismatch" ? (
                <Button type="button" size="sm" variant="outline" onClick={handleSwitchAccount}>
                  Sign out and switch account
                </Button>
              ) : null}
            </div>
          ) : null}

          {user && accessToken ? (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-muted/30 px-3 py-2 text-xs">
                <span>
                  Signed in as <span className="font-mono text-foreground">{user.email}</span>
                </span>
                {meQuery.data ? (
                  <Badge
                    variant={
                      isVerified
                        ? "success"
                        : meQuery.data.email_verification_status === "unavailable"
                          ? "neutral"
                          : "warning"
                    }
                  >
                    {isVerified
                      ? "Email verified"
                      : meQuery.data.email_verification_status === "unavailable"
                        ? "Verification unavailable"
                        : "Email unverified"}
                  </Badge>
                ) : null}
              </div>

              {inviteSetupActive ? (
                <div className="space-y-3 rounded-lg border border-border p-4">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <KeyRound className="size-4 text-muted-foreground" aria-hidden="true" />
                    <span>Set your account password (optional now)</span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    If you just opened a teammate invite for the first time, set a password so you
                    can sign back in later.
                  </p>
                  {passwordStatus ? (
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-950">
                      {passwordStatus}
                    </div>
                  ) : null}
                  {passwordError ? (
                    <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-900">
                      {passwordError}
                    </div>
                  ) : null}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="invite-password">New password</Label>
                      <Input
                        id="invite-password"
                        type="password"
                        autoComplete="new-password"
                        value={newPassword}
                        onChange={(event) => setNewPassword(event.target.value)}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="invite-confirm-password">Confirm password</Label>
                      <Input
                        id="invite-confirm-password"
                        type="password"
                        autoComplete="new-password"
                        value={confirmPassword}
                        onChange={(event) => setConfirmPassword(event.target.value)}
                      />
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={savingPassword}
                    onClick={handlePasswordSetup}
                  >
                    {savingPassword ? "Saving password..." : "Save password"}
                  </Button>
                </div>
              ) : null}

              {pendingInvitations.length > 0 ? (
                <div className="space-y-2.5">
                  <h2 className="text-xs font-semibold tracking-tight text-muted-foreground uppercase">
                    Pending invitations for your verified email
                  </h2>
                  <div className="divide-y divide-border rounded-lg border border-border">
                    {pendingInvitations.map((inv) => (
                      <div
                        key={inv.id}
                        className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <Building2
                              className="size-3.5 text-muted-foreground"
                              aria-hidden="true"
                            />
                            <span className="text-sm font-medium">{inv.workspace_name}</span>
                            <Badge variant="info">{inv.role}</Badge>
                          </div>
                          <p className="text-xs text-muted-foreground">
                            Expires {new Date(inv.expires_at).toLocaleString()}
                          </p>
                        </div>
                        <Button
                          type="button"
                          size="sm"
                          disabled={acceptByIdMutation.isPending}
                          onClick={() => {
                            setErrorMessage(null);
                            setErrorCode(null);
                            acceptByIdMutation.mutate(inv.id);
                          }}
                        >
                          {acceptByIdMutation.isPending ? "Accepting..." : "Accept invitation"}
                        </Button>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              <div className="space-y-3 border-t border-border pt-4">
                <div className="space-y-1.5">
                  <Label htmlFor="invite-token">Accept with invitation token</Label>
                  <Input
                    id="invite-token"
                    value={token}
                    onChange={(event) => setToken(event.target.value)}
                    placeholder="Paste your invitation token"
                  />
                </div>

                <Button
                  type="button"
                  className="w-full"
                  disabled={!token.trim() || acceptByTokenMutation.isPending}
                  onClick={() => {
                    setErrorMessage(null);
                    setErrorCode(null);
                    acceptByTokenMutation.mutate();
                  }}
                >
                  {acceptByTokenMutation.isPending
                    ? "Accepting invitation..."
                    : "Accept invitation by token"}
                </Button>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}

export default function AcceptInvitationPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-lg text-sm text-muted-foreground">Loading invitation...</div>
      }
    >
      <AcceptInvitationContent />
    </Suspense>
  );
}
