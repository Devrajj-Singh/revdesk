import { AlertTriangle } from "lucide-react";

export function AuthConfigNotice() {
  return (
    <div
      role="alert"
      className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950"
    >
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-medium">Supabase Auth environment variables are not configured.</p>
        <p className="text-amber-900">
          Set <code className="font-mono">NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
          <code className="font-mono">NEXT_PUBLIC_SUPABASE_ANON_KEY</code> in{" "}
          <code className="font-mono">apps/web/.env.local</code> to enable sign-in and workspace
          authentication.
        </p>
      </div>
    </div>
  );
}
