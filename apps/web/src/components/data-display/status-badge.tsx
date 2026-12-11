import { AlertCircle, CheckCircle2, Clock, MinusCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";

export type StatusKind = "ok" | "not_implemented" | "loading" | "error";

const STATUS_CONFIG: Record<
  StatusKind,
  {
    label: string;
    variant: "success" | "info" | "neutral" | "danger";
    Icon: typeof CheckCircle2;
  }
> = {
  ok: {
    label: "Operational",
    variant: "success",
    Icon: CheckCircle2,
  },
  not_implemented: {
    label: "Deferred (M1)",
    variant: "info",
    Icon: Clock,
  },
  loading: {
    label: "Checking",
    variant: "neutral",
    Icon: MinusCircle,
  },
  error: {
    label: "Unavailable",
    variant: "danger",
    Icon: AlertCircle,
  },
};

export function StatusBadge({
  status,
  labelOverride,
}: {
  status: StatusKind;
  labelOverride?: string;
}) {
  const config = STATUS_CONFIG[status];
  const Icon = config.Icon;

  return (
    <Badge variant={config.variant}>
      <Icon className="size-3.5" aria-hidden="true" />
      <span>{labelOverride ?? config.label}</span>
    </Badge>
  );
}
