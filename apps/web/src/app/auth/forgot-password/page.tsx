"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthConfigNotice } from "@/features/auth/auth-config-notice";
import { createBrowserSupabaseClient, hasSupabaseBrowserConfig } from "@/lib/supabase/client";
import { sanitizeRedirectPath } from "@/lib/supabase/proxy";

const forgotSchema = z.object({
  email: z.string().email("Enter a valid email address"),
});

type ForgotValues = z.infer<typeof forgotSchema>;

function ForgotPasswordForm() {
  const searchParams = useSearchParams();
  const rawNext = searchParams.get("next");
  const nextPath = rawNext ? sanitizeRedirectPath(rawNext, "/workspaces") : null;
  const configured = hasSupabaseBrowserConfig();
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotValues>({
    resolver: zodResolver(forgotSchema),
  });

  const onSubmit = async (values: ForgotValues) => {
    setServerError(null);
    if (!configured) {
      setServerError("Supabase Auth is not configured in environment variables.");
      return;
    }

    const supabase = createBrowserSupabaseClient();
    const resetTarget = nextPath
      ? `/auth/reset-password?next=${encodeURIComponent(nextPath)}`
      : "/auth/reset-password";
    const redirectTo = `${window.location.origin}/auth/callback?next=${encodeURIComponent(resetTarget)}`;
    const { error } = await supabase.auth.resetPasswordForEmail(values.email.trim(), {
      redirectTo,
    });

    if (error) {
      setServerError(error.message);
      return;
    }

    setSubmittedEmail(values.email.trim());
  };

  const signInHref = nextPath
    ? `/auth/sign-in?next=${encodeURIComponent(nextPath)}`
    : "/auth/sign-in";

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <CardTitle>Recover password</CardTitle>
          <CardDescription>
            Enter your account email and we will send a password reset link.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!configured ? <AuthConfigNotice /> : null}

          {submittedEmail ? (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              If an account exists for <span className="font-mono">{submittedEmail}</span>, a
              password recovery email has been requested.
            </div>
          ) : null}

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
              <Label htmlFor="email">Account email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@agency.example"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
              {errors.email ? <p className="text-xs text-red-700">{errors.email.message}</p> : null}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting || !configured}>
              {isSubmitting ? "Sending reset link..." : "Send reset link"}
            </Button>
          </form>

          <p className="text-center text-xs text-muted-foreground">
            <Link href={signInHref} className="underline-offset-4 hover:underline">
              Back to sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

export default function ForgotPasswordPage() {
  return (
    <Suspense
      fallback={<div className="mx-auto max-w-md text-sm text-muted-foreground">Loading...</div>}
    >
      <ForgotPasswordForm />
    </Suspense>
  );
}
