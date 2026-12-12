"use client";

import { Layers3, LogIn, LogOut } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Suspense, type ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AuthUrlFragmentListener } from "@/features/auth/auth-url-fragment-listener";
import { useSupabaseSession } from "@/features/auth/use-supabase-session";
import { WorkspaceSelector } from "@/features/workspaces/workspace-selector";
import { clearStoredWorkspaceId } from "@/features/workspaces/workspace-storage";
import { createBrowserSupabaseClient } from "@/lib/supabase/client";

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { configured, user } = useSupabaseSession();

  const handleSignOut = async () => {
    clearStoredWorkspaceId();
    if (configured) {
      const supabase = createBrowserSupabaseClient();
      await supabase.auth.signOut();
    }
    router.push("/auth/sign-in");
    router.refresh();
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50/60 text-foreground">
      <header className="sticky top-0 z-20 border-b border-border bg-background/95 backdrop-blur-xs">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="flex items-center gap-2 text-sm font-semibold tracking-tight text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <span className="flex size-7 items-center justify-center rounded-lg bg-slate-900 text-white">
                <Layers3 className="size-4" aria-hidden="true" />
              </span>
              <span>RevDesk</span>
            </Link>
            <Badge variant="info">M1 Identity &amp; Workspaces</Badge>
          </div>

          <nav aria-label="Primary" className="flex items-center gap-3 text-sm">
            <Link
              href="/"
              className="text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              Status
            </Link>
            <Link
              href="/workspaces"
              className="text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              Workspaces
            </Link>

            <Suspense fallback={null}>
              <AuthUrlFragmentListener />
              <WorkspaceSelector />
            </Suspense>

            {user ? (
              <div className="flex items-center gap-2">
                <span className="hidden text-xs text-muted-foreground md:inline">{user.email}</span>
                <Button type="button" variant="outline" size="sm" onClick={handleSignOut}>
                  <LogOut className="size-3.5" aria-hidden="true" />
                  <span>Sign out</span>
                </Button>
              </div>
            ) : (
              <Link
                href="/auth/sign-in"
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-background px-2.5 text-xs font-medium transition-colors hover:bg-muted"
              >
                <LogIn className="size-3.5" aria-hidden="true" />
                <span>Sign in</span>
              </Link>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-10">{children}</main>

      <footer className="border-t border-border bg-background">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-5 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>RevDesk — Multi-tenant B2B CRM &amp; Revenue Operations Workspace (Milestone M1).</p>
          <p>Identity, workspaces, RBAC, and tenant RLS baseline; CRM records start in M2.</p>
        </div>
      </footer>
    </div>
  );
}
