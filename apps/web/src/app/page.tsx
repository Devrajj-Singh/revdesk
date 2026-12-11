import { Database, Lock, ServerCog } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SystemStatusPanel } from "@/features/system-status";

const FOUNDATION_PILLARS = [
  {
    title: "Next.js App Router Web Shell",
    description:
      "TypeScript strict mode, Tailwind CSS, shadcn/ui primitives, Zod env validation, TanStack Query, and typed API client.",
    status: "M0 Ready",
    Icon: ServerCog,
  },
  {
    title: "FastAPI Modular Monolith",
    description:
      "Pydantic Settings validation, structured JSON logging, request-ID tracing, CORS controls, and health/readiness endpoints.",
    status: "M0 Ready",
    Icon: Database,
  },
  {
    title: "Supabase Auth & Multi-Tenant RLS",
    description:
      "Cookie-aware SSR/browser Supabase helpers are scaffolded; JWT verification and workspace RLS enforcement roll out in M1.",
    status: "Deferred to M1",
    Icon: Lock,
  },
];

export default function HomePage() {
  return (
    <div className="space-y-10">
      <section className="rounded-xl border border-border bg-background p-6 shadow-xs sm:p-8">
        <div className="max-w-3xl space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="info">Milestone M0</Badge>
            <Badge variant="neutral">Engineering Foundation</Badge>
          </div>

          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            RevDesk — AI-Powered CRM &amp; Revenue Operations Workspace
          </h1>

          <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
            A focused, multi-tenant B2B CRM designed for agencies, consultancies, and service
            businesses to manage leads, contacts, companies, deals, activities, and human-reviewed
            AI assistance. This public status workspace verifies the M0 application foundation
            before identity, tenancy, and CRM modules are introduced in M1+.
          </p>
        </div>
      </section>

      <section id="architecture" aria-labelledby="architecture-heading" className="space-y-4">
        <div>
          <h2 id="architecture-heading" className="text-lg font-semibold tracking-tight">
            Engineering Baseline
          </h2>
          <p className="text-sm text-muted-foreground">
            Core runtime layers established in Milestone M0 without premature business or auth
            logic.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {FOUNDATION_PILLARS.map(({ title, description, status, Icon }) => (
            <Card key={title}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Icon className="size-4 text-muted-foreground" aria-hidden="true" />
                  <Badge variant={status === "M0 Ready" ? "success" : "info"}>{status}</Badge>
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
