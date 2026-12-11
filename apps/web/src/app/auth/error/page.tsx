"use client";

import { AlertCircle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

function AuthErrorContent() {
  const searchParams = useSearchParams();
  const reason = searchParams.get("reason") ?? "Authentication could not be completed.";

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2 text-red-700">
            <AlertCircle className="size-4" aria-hidden="true" />
            <CardTitle>Authentication failed</CardTitle>
          </div>
          <CardDescription>
            Your sign-in, email confirmation, or recovery link could not be verified.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
            {reason}
          </p>
          <div className="flex gap-3 text-xs">
            <Link
              href="/auth/sign-in"
              className="inline-flex h-8 items-center rounded-lg bg-primary px-3 font-medium text-primary-foreground"
            >
              Return to sign in
            </Link>
            <Link
              href="/auth/forgot-password"
              className="inline-flex h-8 items-center rounded-lg border border-border px-3 font-medium"
            >
              Reset password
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
