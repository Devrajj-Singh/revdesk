import type { LeadListFilters } from "../../types/leads";

export function buildLeadsQueryString(filters: LeadListFilters = {}): string {
  const params = new URLSearchParams();
  if (filters.search?.trim()) {
    params.set("search", filters.search.trim());
  }
  if (filters.status) {
    params.set("status", filters.status);
  }
  if (filters.source) {
    params.set("source", filters.source);
  }
  if (filters.unassigned) {
    params.set("unassigned", "true");
  } else if (filters.assigned_to) {
    params.set("assigned_to", filters.assigned_to);
  }
  if (filters.created_from) {
    params.set("created_from", `${filters.created_from}T00:00:00Z`);
  }
  if (filters.created_to) {
    params.set("created_to", `${filters.created_to}T23:59:59Z`);
  }
  if (filters.include_archived) {
    params.set("include_archived", "true");
  }
  if (filters.sort_by) {
    params.set("sort_by", filters.sort_by);
  }
  if (filters.sort_dir) {
    params.set("sort_dir", filters.sort_dir);
  }
  if (filters.page) {
    params.set("page", String(filters.page));
  }
  if (filters.page_size) {
    params.set("page_size", String(filters.page_size));
  }
  const encoded = params.toString();
  return encoded ? `?${encoded}` : "";
}
