"use client";

import { useQuery } from "@tanstack/react-query";
import { RefreshCw, Server, Settings2 } from "lucide-react";

import { StatusBadge, type StatusKind } from "@/components/data-display/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchApiHealth, fetchApiReadiness, fetchApiV1Health } from "@/lib/api-client";
import { validatePublicEnv } from "@/lib/validation/env";

function mapReadinessStatus(status: "ok" | "not_implemented" | "unavailable"): StatusKind {
  if (status === "ok") {
    return "ok";
  }
  if (status === "not_implemented") {
    return "not_implemented";
  }
  return "error";
}

export function SystemStatusPanel() {
  const envSummary = validatePublicEnv();

  const healthQuery = useQuery({
    queryKey: ["api-health"],
    queryFn: ({ signal }) => fetchApiHealth(signal),
  });

  const readinessQuery = useQuery({
    queryKey: ["api-readiness"],
    queryFn: ({ signal }) => fetchApiReadiness(signal),
  });

  const v1HealthQuery = useQuery({
    queryKey: ["api-v1-health"],
    queryFn: ({ signal }) => fetchApiV1Health(signal),
  });

  const isRefreshing =
    healthQuery.isFetching || readinessQuery.isFetching || v1HealthQuery.isFetching;

  const handleRefresh = () => {
    void healthQuery.refetch();
    void readinessQuery.refetch();
    void v1HealthQuery.refetch();
  };

  const apiOverallStatus: StatusKind =
    healthQuery.isLoading || readinessQuery.isLoading || v1HealthQuery.isLoading
      ? "loading"
      : healthQuery.isSuccess && readinessQuery.isSuccess && v1HealthQuery.isSuccess
        ? "ok"
        : "error";

  return (
    <section id="system-status" aria-labelledby="system-status-heading" className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="system-status-heading" className="text-lg font-semibold tracking-tight">
            Live System Status
          </h2>
          <p className="text-sm text-muted-foreground">
            Real-time checks against the local FastAPI service and frontend environment schema.
          </p>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleRefresh}
          disabled={isRefreshing}
        >
          <RefreshCw
            className={`size-3.5 ${isRefreshing ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <span>{isRefreshing ? "Checking..." : "Refresh checks"}</span>
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Server className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>FastAPI Backend</CardTitle>
              </div>
              <StatusBadge
                status={apiOverallStatus}
                labelOverride={
                  apiOverallStatus === "ok"
                    ? "Connected"
                    : apiOverallStatus === "loading"
                      ? "Connecting"
                      : "Offline"
                }
              />
            </div>
            <CardDescription>
              Target endpoint: <code className="font-mono text-xs">{envSummary.apiBaseUrl}</code>
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-3 text-sm">
            {apiOverallStatus === "error" ? (
              <div className="rounded-lg border border-red-200 bg-red-50/70 p-3 text-xs text-red-900">
                <p className="font-medium">Unable to reach FastAPI health endpoints.</p>
                <p className="mt-1 text-red-800">
                  Start the API server locally with{" "}
                  <code className="font-mono">
                    uv run uvicorn revdesk_api.main:app --reload --port 8000
                  </code>{" "}
                  inside <code className="font-mono">apps/api</code>.
                </p>
              </div>
            ) : null}

            <dl className="divide-y divide-border rounded-lg border border-border bg-muted/30">
              <div className="flex items-center justify-between gap-3 px-3 py-2">
                <dt className="font-mono text-xs text-muted-foreground">GET /health</dt>
                <dd>
                  <StatusBadge
                    status={
                      healthQuery.isLoading ? "loading" : healthQuery.isSuccess ? "ok" : "error"
                    }
                    labelOverride={
                      healthQuery.isSuccess
                        ? `OK (${healthQuery.data.version})`
                        : healthQuery.isLoading
                          ? "Checking"
                          : "Unreachable"
                    }
                  />
                </dd>
              </div>

              <div className="flex items-center justify-between gap-3 px-3 py-2">
                <dt className="font-mono text-xs text-muted-foreground">GET /api/v1/health</dt>
                <dd>
                  <StatusBadge
                    status={
                      v1HealthQuery.isLoading ? "loading" : v1HealthQuery.isSuccess ? "ok" : "error"
                    }
                    labelOverride={
                      v1HealthQuery.isSuccess
                        ? `OK (${v1HealthQuery.data.api_version})`
                        : v1HealthQuery.isLoading
                          ? "Checking"
                          : "Unreachable"
                    }
                  />
                </dd>
              </div>

              {readinessQuery.isSuccess ? (
                Object.entries(readinessQuery.data.checks).map(([name, check]) => (
                  <div key={name} className="flex items-center justify-between gap-3 px-3 py-2">
                    <div>
                      <dt className="text-xs font-medium capitalize">{name} check</dt>
                      <p className="text-xs text-muted-foreground">{check.detail}</p>
                    </div>
                    <dd className="shrink-0">
                      <StatusBadge status={mapReadinessStatus(check.status)} />
                    </dd>
                  </div>
                ))
              ) : (
                <div className="flex items-center justify-between gap-3 px-3 py-2">
                  <dt className="font-mono text-xs text-muted-foreground">GET /ready</dt>
                  <dd>
                    <StatusBadge
                      status={readinessQuery.isLoading ? "loading" : "error"}
                      labelOverride={readinessQuery.isLoading ? "Checking" : "Unreachable"}
                    />
                  </dd>
                </div>
              )}
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Settings2 className="size-4 text-muted-foreground" aria-hidden="true" />
                <CardTitle>Frontend Environment</CardTitle>
              </div>
              <StatusBadge
                status={envSummary.valid ? "ok" : "error"}
                labelOverride={envSummary.valid ? "Validated" : "Invalid"}
              />
            </div>
            <CardDescription>
              Validated via Zod without requiring secrets to render public routes.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-3 text-sm">
            <dl className="divide-y divide-border rounded-lg border border-border bg-muted/30">
              <div className="flex items-center justify-between gap-3 px-3 py-2">
                <dt className="font-mono text-xs text-muted-foreground">
                  NEXT_PUBLIC_API_BASE_URL
                </dt>
                <dd className="font-mono text-xs">{envSummary.apiBaseUrl}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 px-3 py-2">
                <dt className="font-mono text-xs text-muted-foreground">Supabase Browser/SSR</dt>
                <dd>
                  <StatusBadge
                    status={envSummary.supabaseConfigured ? "ok" : "not_implemented"}
                    labelOverride={
                      envSummary.supabaseConfigured ? "Configured" : "Optional until M1"
                    }
                  />
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 px-3 py-2">
                <dt className="text-xs font-medium">Server Secret Isolation</dt>
                <dd>
                  <StatusBadge status="ok" labelOverride="No secrets in NEXT_PUBLIC_*" />
                </dd>
              </div>
            </dl>

            {envSummary.issues.length > 0 ? (
              <div className="rounded-lg border border-red-200 bg-red-50/70 p-3 text-xs text-red-900">
                <p className="font-medium">Environment validation issues:</p>
                <ul className="mt-1 list-disc pl-4">
                  {envSummary.issues.map((issue) => (
                    <li key={issue}>{issue}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
