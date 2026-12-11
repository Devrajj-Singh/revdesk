"use client";

import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, MailCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthConfigNotice } from "@/features/auth/auth-config-notice";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { setStoredWorkspaceId } from "@/features/workspaces/workspace-storage";
import { acceptInvitation, ApiClientError } from "@/lib/api-client";

function AcceptInvitationContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") ?? "";
  const [token, setToken] = useState(initialToken);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [acceptedWorkspaceId, setAcceptedWorkspaceId] = useState<string | null>(null);

  const { configured, loading, user, accessToken } = useSupabaseSession();

  const acceptMutation = useMutation({
    mutationFn: () => acceptInvitation(accessToken!, token.trim()),
    onSuccess: (result) => {
      setErrorMessage(null);
      setStoredWorkspaceId(result.workspace_id);
      setAcceptedWorkspaceId(result.workspace_id);
      setTimeout(() => {
        router.push(`/workspaces/${result.workspace_id}/members`);
      }, 800);
    },
    onError: (error) => {
      setErrorMessage(
        error instanceof ApiClientError ? error.message : "Unable to accept invitation.",
      );
    },
  });

  const nextParam = token
    ? `/invitations/accept?token=${encodeURIComponent(token)}`
    : "/invitations/accept";

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <MailCheck className="size-4 text-muted-foreground" aria-hidden="true" />
            <CardTitle>Accept workspace invitation</CardTitle>
          </div>
          <CardDescription>
            Your authenticated, verified email must match the invited address.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!configured ? <AuthConfigNotice /> : null}

          {!loading && configured && (!user || !accessToken) ? (
            <div className="space-y-3 rounded-lg border border-border bg-muted/40 p-4 text-xs">
              <p className="text-muted-foreground">
                Sign in with your invited email address to accept this workspace invitation.
              </p>
              <div className="flex gap-2">
                <Link
                  href={`/auth/sign-in?next=${encodeURIComponent(nextParam)}`}
                  className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
                >
                  Sign in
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

          {errorMessage ? (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
            >
              {errorMessage}
            </div>
          ) : null}

          {user && accessToken ? (
            <div className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Signed in as <span className="font-mono text-foreground">{user.email}</span>
              </p>

              <div className="space-y-1.5">
                <Label htmlFor="invite-token">Invitation token</Label>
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
                disabled={!token.trim() || acceptMutation.isPending}
                onClick={() => {
                  setErrorMessage(null);
                  acceptMutation.mutate();
                }}
              >
                {acceptMutation.isPending ? "Accepting invitation..." : "Accept invitation"}
              </Button>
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
        <div className="mx-auto max-w-md text-sm text-muted-foreground">Loading invitation...</div>
      }
    >
      <AcceptInvitationContent />
    </Suspense>
  );
}
