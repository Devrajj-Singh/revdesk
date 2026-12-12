import type { LeadSource, LeadStatus } from "@/types/leads";

export const LEAD_STATUS_OPTIONS: { value: LeadStatus; label: string }[] = [
  { value: "new", label: "New" },
  { value: "working", label: "Working" },
  { value: "qualified", label: "Qualified" },
  { value: "unqualified", label: "Unqualified" },
  { value: "converted", label: "Converted" },
];

export const LEAD_SOURCE_OPTIONS: { value: LeadSource; label: string }[] = [
  { value: "manual", label: "Manual" },
  { value: "website", label: "Website" },
  { value: "inbound", label: "Inbound" },
  { value: "referral", label: "Referral" },
  { value: "outbound", label: "Outbound" },
  { value: "event", label: "Event" },
  { value: "partner", label: "Partner" },
  { value: "api", label: "API" },
  { value: "csv_import", label: "CSV Import" },
  { value: "other", label: "Other" },
];

export function leadStatusBadgeVariant(
  status: LeadStatus,
): "neutral" | "info" | "success" | "warning" {
  switch (status) {
    case "new":
      return "neutral";
    case "working":
      return "info";
    case "qualified":
    case "converted":
      return "success";
    case "unqualified":
      return "warning";
  }
}

export function leadStatusLabel(status: LeadStatus): string {
  return LEAD_STATUS_OPTIONS.find((item) => item.value === status)?.label ?? status;
}

export function leadSourceLabel(source: LeadSource): string {
  return LEAD_SOURCE_OPTIONS.find((item) => item.value === source)?.label ?? source;
}
