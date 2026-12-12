import { AlertTriangle, ExternalLink } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { leadStatusBadgeVariant, leadStatusLabel } from "@/features/leads/lead-constants";
import type { LeadDuplicateCandidate } from "@/types/leads";

export function DuplicateCandidatesAlert({
  candidates,
  workspaceId,
  title = "Potential duplicate leads found in this workspace",
}: {
  candidates: LeadDuplicateCandidate[];
  workspaceId: string;
  title?: string;
}) {
  if (candidates.length === 0) {
    return null;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="space-y-3 rounded-lg border border-amber-300 bg-amber-50/80 p-4 text-xs text-amber-950"
    >
      <div className="flex items-start gap-2">
        <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-semibold">{title}</p>
          <p className="text-amber-900">
            RevDesk does not auto-merge leads. Review existing records below to avoid duplicate
            outreach.
          </p>
        </div>
      </div>

      <div className="divide-y divide-amber-200 rounded-md border border-amber-200 bg-white">
        {candidates.map((candidate, index) => (
          <div
            key={candidate.id ?? `masked-${index}`}
            className="flex flex-col gap-2 p-3 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-foreground">{candidate.full_name}</span>
                <Badge variant={leadStatusBadgeVariant(candidate.status)}>
                  {leadStatusLabel(candidate.status)}
                </Badge>
                {candidate.matched_on.map((field) => (
                  <Badge key={field} variant="warning">
                    Matched {field}
                  </Badge>
                ))}
              </div>
              {candidate.accessible ? (
                <p className="text-muted-foreground">
                  {[candidate.company_name, candidate.email, candidate.phone]
                    .filter(Boolean)
                    .join(" · ") || "No extra contact details"}
                </p>
              ) : (
                <p className="text-muted-foreground">
                  Owned by another teammate; contact details are restricted by role policy.
                </p>
              )}
            </div>

            {candidate.accessible && candidate.id ? (
              <Link
                href={`/workspaces/${workspaceId}/leads/${candidate.id}`}
                className="inline-flex h-7 shrink-0 items-center gap-1 rounded-md border border-border px-2.5 font-medium text-foreground hover:bg-muted"
              >
                <span>Open lead</span>
                <ExternalLink className="size-3" aria-hidden="true" />
              </Link>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}
