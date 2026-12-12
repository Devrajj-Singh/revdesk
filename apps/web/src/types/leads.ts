export type LeadStatus = "new" | "working" | "qualified" | "unqualified" | "converted";

export type LeadSource =
  | "manual"
  | "website"
  | "inbound"
  | "referral"
  | "outbound"
  | "event"
  | "partner"
  | "api"
  | "csv_import"
  | "other";

export type LeadSortField =
  "created_at" | "updated_at" | "full_name" | "company_name" | "status" | "source";

export type SortDirection = "asc" | "desc";

export interface LeadDuplicateCandidate {
  id: string | null;
  full_name: string;
  company_name: string | null;
  email: string | null;
  phone: string | null;
  status: LeadStatus;
  assigned_to: string | null;
  matched_on: ("email" | "phone")[];
  accessible: boolean;
}

export interface LeadRecord {
  id: string;
  workspace_id: string;
  first_name: string | null;
  last_name: string | null;
  full_name: string;
  email: string | null;
  phone: string | null;
  company_name: string | null;
  job_title: string | null;
  source: LeadSource;
  status: LeadStatus;
  notes: string | null;
  assigned_to: string | null;
  assigned_to_display_name: string | null;
  created_by: string;
  converted_contact_id: string | null;
  converted_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LeadMutationResponse {
  lead: LeadRecord;
  duplicate_candidates: LeadDuplicateCandidate[];
}

export interface LeadDetailResponse {
  lead: LeadRecord;
  duplicate_candidates: LeadDuplicateCandidate[];
}

export interface LeadListResponse {
  items: LeadRecord[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface LeadListFilters {
  search?: string;
  status?: LeadStatus | "";
  source?: LeadSource | "";
  assigned_to?: string;
  unassigned?: boolean;
  created_from?: string;
  created_to?: string;
  include_archived?: boolean;
  sort_by?: LeadSortField;
  sort_dir?: SortDirection;
  page?: number;
  page_size?: number;
}

export interface LeadCreateInput {
  first_name?: string | null;
  last_name?: string | null;
  full_name?: string | null;
  email?: string | null;
  phone?: string | null;
  company_name?: string | null;
  job_title?: string | null;
  source?: LeadSource;
  status?: Exclude<LeadStatus, "converted">;
  notes?: string | null;
  assigned_to?: string | null;
}

export interface LeadUpdateInput {
  first_name?: string | null;
  last_name?: string | null;
  full_name?: string | null;
  email?: string | null;
  phone?: string | null;
  company_name?: string | null;
  job_title?: string | null;
  source?: LeadSource;
  status?: LeadStatus;
  notes?: string | null;
  assigned_to?: string | null;
}
