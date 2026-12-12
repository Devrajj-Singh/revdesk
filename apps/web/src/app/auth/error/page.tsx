"use client";

import { AlertCircle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { sanitizeRedirectPath } from "@/lib/supabase/proxy";

function AuthErrorContent() {
  const searchParams = useSearchParams();
  const reason = searchParams.get("reason") ?? "Authentication could not be completed.";
  const errorCode = searchParams.get("error_code");
  const rawNext = searchParams.get("next");
  const nextPath = rawNext ? sanitizeRedirectPath(rawNext, "/workspaces") : null;
  const isOtpExpired =
    errorCode === "otp_expired" || reason.toLowerCase().includes("invalid or has expired");

  const signInHref = nextPath
    ? `/auth/sign-in?next=${encodeURIComponent(nextPath)}`
    : "/auth/sign-in";
  const forgotHref = nextPath
    ? `/auth/forgot-password?next=${encodeURIComponent(nextPath)}`
    : "/auth/forgot-password";

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2 text-red-700">
            <AlertCircle className="size-4" aria-hidden="true" />
            <CardTitle>
              {isOtpExpired ? "Email link expired or already used" : "Authentication failed"}
            </CardTitle>
          </div>
          <CardDescription>
            {isOtpExpired
              ? "Supabase verification and invitation links are single-use and time-limited."
              : "Your sign-in, email confirmation, or recovery link could not be verified."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
            {reason}
          </p>

          {isOtpExpired ? (
            <p className="text-xs leading-relaxed text-muted-foreground">
              If your account was already created on first click, sign in (or set a password via
              password recovery) to accept any pending workspace invitations, or ask a workspace
              owner to resend a fresh invitation link.
            </p>
          ) : null}

          <div className="flex flex-wrap gap-2 text-xs">
            <Link
              href={signInHref}
              className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
            >
              Sign in
            </Link>
            <Link
              href={forgotHref}
              className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
            >
              Set / reset password
            </Link>
            <Link
              href="/workspaces"
              className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
            >
              Workspaces
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export default function AuthErrorPage() {
  return (
    <Suspense
      fallback={<div className="mx-auto max-w-md text-sm text-muted-foreground">Loading...</div>}
    >
      <AuthErrorContent />
    </Suspense>
  );
}
