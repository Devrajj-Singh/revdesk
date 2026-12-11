"use client";

import { MailCheck } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { StatusBadge } from "@/components/data-display/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthConfigNotice } from "@/features/auth/auth-config-notice";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { createBrowserSupabaseClient } from "@/lib/supabase/client";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const initialEmail = searchParams.get("email") ?? "";
  const { configured, user } = useSupabaseSession();

  const [email, setEmail] = useState(initialEmail);
  const [sending, setSending] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isVerified = Boolean(user?.email_confirmed_at);

  const handleResend = async () => {
    setStatusMessage(null);
    setErrorMessage(null);

    const targetEmail = (user?.email ?? email).trim();
    if (!targetEmail) {
      setErrorMessage("Enter your email address to resend verification.");
      return;
    }

    setSending(true);
    try {
      const supabase = createBrowserSupabaseClient();
      const { error } = await supabase.auth.resend({
        type: "signup",
        email: targetEmail,
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback`,
        },
      });
      if (error) {
        setErrorMessage(error.message);
      } else {
        setStatusMessage(`Verification email requested for ${targetEmail}. Check your inbox.`);
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <MailCheck className="size-4 text-muted-foreground" aria-hidden="true" />
              <CardTitle>Email verification</CardTitle>
            </div>
            <StatusBadge
              status={isVerified ? "ok" : "loading"}
              labelOverride={isVerified ? "Verified" : "Pending"}
            />
          </div>
          <CardDescription>
            Confirm your email address before accepting workspace invitations or managing teams.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!configured ? <AuthConfigNotice /> : null}

          {isVerified ? (
            <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <p className="font-medium">
                Email <span className="font-mono">{user?.email}</span> is verified.
              </p>
              <Link
                href="/workspaces"
                className="inline-flex h-8 items-center rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground"
              >
                Continue to workspaces
              </Link>
            </div>
          ) : (
            <>
              <p className="text-sm text-muted-foreground">
                We sent a verification link to your inbox. Click the link in that email to activate
                your session, or request another verification email below.
              </p>

              <div className="space-y-1.5">
                <Label htmlFor="verify-email">Email address</Label>
                <Input
                  id="verify-email"
                  type="email"
                  value={user?.email ?? email}
                  onChange={(event) => setEmail(event.target.value)}
                  disabled={Boolean(user?.email)}
                  placeholder="you@agency.example"
                />
              </div>

              {statusMessage ? (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                  {statusMessage}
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

              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={handleResend}
                disabled={sending || !configured}
              >
                {sending ? "Sending verification..." : "Resend verification email"}
              </Button>
            </>
          )}

          <p className="text-center text-xs text-muted-foreground">
            <Link href="/auth/sign-in" className="underline-offset-4 hover:underline">
              Back to sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-md text-sm text-muted-foreground">
          Loading verification status...
        </div>
      }
    >
      <VerifyEmailContent />
    </Suspense>
  );
}
