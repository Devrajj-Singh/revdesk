import { Database, Lock, ServerCog } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SystemStatusPanel } from "@/features/system-status";

const FOUNDATION_PILLARS = [
  {
    title: "Supabase Auth & Session Proxy",
    description:
      "Cookie-aware @supabase/ssr PKCE sessions, Next.js proxy refresh, email verification, password recovery, and protected routes.",
    status: "M1 Ready",
    Icon: Lock,
  },
  {
    title: "FastAPI JWT & RBAC Engine",
    description:
      "Independent JWKS/HS256 bearer verification, centralized 4-role RBAC matrix, and atomic workspace/invitation services.",
    status: "M1 Ready",
    Icon: ServerCog,
  },
  {
    title: "PostgreSQL RLS & Tenant Isolation",
    description:
      "Least-privilege runtime DB role, transaction-local app.workspace_id/app.user_id context, and fail-closed row-level security.",
    status: "M1 Ready",
    Icon: Database,
  },
];

export default function HomePage() {
  return (
    <div className="space-y-10">
      <section className="rounded-xl border border-border bg-background p-6 shadow-xs sm:p-8">
        <div className="max-w-3xl space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="info">Milestone M1</Badge>
            <Badge variant="neutral">Identity, Workspaces &amp; Tenant Security</Badge>
          </div>

          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            RevDesk — AI-Powered CRM &amp; Revenue Operations Workspace
          </h1>

          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            A focused, multi-tenant B2B CRM designed for agencies, consultancies, and service
            businesses. Milestone M1 establishes verified Supabase authentication, isolated
            organization workspaces, role-based access control, and PostgreSQL row-level security
            before CRM records roll out in M2+.
          </p>

          <div className="flex flex-wrap gap-3 pt-1">
            <Link
              href="/workspaces"
              className="inline-flex h-9 items-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Open Workspaces
            </Link>
            <Link
              href="/auth/sign-in"
              className="inline-flex h-9 items-center rounded-lg border border-border bg-background px-4 text-sm font-medium hover:bg-muted"
            >
              Sign in
            </Link>
          </div>
        </div>
      </section>

      <section id="architecture" aria-labelledby="architecture-heading" className="space-y-4">
        <div>
          <h2 id="architecture-heading" className="text-lg font-semibold tracking-tight">
            M1 Security &amp; Tenancy Baseline
          </h2>
          <p className="text-sm text-muted-foreground">
            Identity, workspace onboarding, invitations, RBAC, and tenant isolation layers.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {FOUNDATION_PILLARS.map(({ title, description, status, Icon }) => (
            <Card key={title}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Icon className="size-4 text-muted-foreground" aria-hidden="true" />
                  <Badge variant="success">{status}</Badge>
                </div>
                <CardTitle className="pt-1">{title}</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription className="leading-relaxed">{description}</CardDescription>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <SystemStatusPanel />
    </div>
  );
}
