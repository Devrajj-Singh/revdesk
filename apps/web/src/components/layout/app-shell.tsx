import { Layers3, ShieldCheck } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50/60 text-foreground">
      <header className="sticky top-0 z-20 border-b border-border bg-background/95 backdrop-blur-xs">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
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
            <Badge variant="info">M0 Foundation</Badge>
          </div>

          <nav
            aria-label="Primary"
            className="flex items-center gap-5 text-sm text-muted-foreground"
          >
            <a
              href="#architecture"
              className="transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              Architecture
            </a>
            <a
              href="#system-status"
              className="transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              System Status
            </a>
            <span className="hidden items-center gap-1.5 rounded-md border border-dashed border-border px-2.5 py-1 text-xs text-muted-foreground sm:inline-flex">
              <ShieldCheck className="size-3.5" aria-hidden="true" />
              <span>Workspace &amp; Auth in M1</span>
            </span>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-10">{children}</main>

      <footer className="border-t border-border bg-background">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-5 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>RevDesk — Multi-tenant B2B CRM &amp; Revenue Operations Workspace (Milestone M0).</p>
          <p>Engineering baseline only; CRM modules and authentication roll out in M1+.</p>
        </div>
      </footer>
    </div>
  );
}
