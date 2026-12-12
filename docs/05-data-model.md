# 05 — Data Model and Database Design

## Tenancy rule

`workspace_id` is mandatory on every tenant-owned table. Every query, unique constraint, foreign-key relationship, export, background job, and audit lookup must be workspace-aware. IDs are UUIDs. Store timestamps as `timestamptz` in UTC.

## Core entities

| Entity | Purpose | Important relationships |
|---|---|---|
| `profiles` | App-facing user profile linked to Supabase Auth | One profile per auth user |
| `workspaces` | Tenant/company workspace | Has memberships, pipeline stages, CRM data |
| `workspace_memberships` | User's role in a workspace | Workspace + Supabase user |
| `workspace_invitations` | Pending/accepted invitations | Workspace, inviter, target email |
| `pipeline_stages` | Workspace-specific deal stages | Deals reference one stage |
| `leads` | Prospects not yet converted | Assigned member; may be converted once |
| `companies` | Prospect/customer organizations | Has contacts and deals |
| `contacts` | Individual people | Optional company association |
| `deals` | Sales opportunities | Optional company/contact, required stage and owner |
| `tasks` | Follow-up work | Optional association with one CRM entity |
| `activities` | Interaction timeline | Associated to one CRM entity |
| `audit_logs` | Append-only security/business trail | Actor and affected entity |
| `ai_generations` | AI request metadata and result | Workspace, actor, optional lead |

## Key constraints

- `workspace_memberships`: unique `(workspace_id, user_id)`.
- `pipeline_stages`: unique `(workspace_id, position)` and `(workspace_id, name)`.
- `deals`: amount must be zero or greater; currency is ISO-4217-style 3-character code; stage must belong to same workspace.
- `tasks`: at most one linked entity in the MVP (lead, contact, company, or deal), or no linked entity.
- `activities`: exactly one linked entity in the MVP.
- `leads`: converted status requires `converted_at`; non-converted status must not set it; `email` is normalized lowercase trimmed (`NULL` if empty) and `phone_normalized` stores canonical digits-only (`7`–`15` digits); `source` is restricted to `manual`, `website`, `inbound`, `referral`, `outbound`, `event`, `partner`, `api`, `csv_import`, `other`; neither email nor phone is globally or workspace-uniquely constrained so multiple workspaces or legitimate repeat submissions are never silently blocked across tenants.
- **Lead lifecycle & status transitions (Issue #11):**
  - Allowed statuses: `new`, `working`, `qualified`, `unqualified`, `converted`.
  - Validated transitions via CRUD (`PATCH /leads/{lead_id}`):
    - `new` -> `new`, `working`, `qualified`, `unqualified`
    - `working` -> `working`, `qualified`, `unqualified`
    - `qualified` -> `qualified`, `working`, `unqualified`
    - `unqualified` -> `unqualified`, `working` (must reopen to `working` before `qualified`)
    - `converted` cannot be entered on create/update or exited via CRUD (reserved for Issue #14 conversion workflow).
- **Duplicate-candidate detection strategy & limitations:**
  - Non-archived leads in the active `workspace_id` (`archived_at IS NULL`) are matched exactly on normalized `lower(email)` and/or canonical digits-only `phone_normalized` (`7`–`15` digits), with optional exclusion of the edited `lead_id`.
  - Records are never auto-merged or silently rejected, and cross-workspace records are never queried or exposed (enforced by both service filters and PostgreSQL forced RLS).
  - For `sales_rep` callers, matching leads owned by teammates are flagged (`accessible: false`, `matched_on`, `status`) without disclosing the teammate's PII.
  - Limitation: fuzzy company/name matching (e.g., phonetic similarity or domain heuristics) and automatic phone country-code inference for national-only formats are deferred; leads lacking both email and phone cannot be duplicate-matched.
- All foreign-key relationships that cross tenant-owned entities should include workspace identity or be verified in the service layer and protected by composite constraints where practical.

## Suggested indexes

- Leads: `(workspace_id, status, created_at DESC)`, `(workspace_id, assigned_to, status)`, `(workspace_id, lower(email))` where `email IS NOT NULL`, `(workspace_id, phone_normalized)` where `phone_normalized IS NOT NULL AND archived_at IS NULL`, `(workspace_id, source, created_at DESC)`, `(workspace_id, created_by)`, `(workspace_id, created_at DESC)` where `archived_at IS NULL`.
- Contacts: `(workspace_id, created_at DESC)`, normalized email lookup.
- Companies: `(workspace_id, name)`, normalized domain lookup.
- Deals: `(workspace_id, pipeline_stage_id, created_at DESC)`, `(workspace_id, owner_user_id, expected_close_date)`.
- Tasks: `(workspace_id, assigned_to, status, due_at)`.
- Activities: `(workspace_id, entity_type, entity_id, occurred_at DESC)` if polymorphic links are used; baseline schema uses explicit entity columns.
- Audit logs: `(workspace_id, created_at DESC)`, `(workspace_id, entity_type, entity_id)`.

## Deletion and retention

- Prefer archive/soft-delete for leads, contacts, companies, and deals in the initial product so reports and audit context remain coherent.
- Audit events are append-only to normal users; implement a retention policy before real customer use.
- Workspace deletion is a separate owner-only workflow and is out of MVP; do not expose a generic cascade-delete endpoint.
- User deletion must account for memberships, ownership, audit attribution, and legal retention; do not simply cascade-delete business records.

## Data migration

Use Supabase SQL migrations as the source of truth in strict numeric order:

1. `supabase/migrations/0001_revdesk_schema.sql` — core schema, composite tenant foreign keys, `private.current_workspace_id()` / `private.current_user_id()`, and baseline fail-closed RLS policies.
2. `supabase/migrations/0002_identity_workspace_security.sql` — additive M1 changes: `workspace_invitations.token_hash` (unique partial index), `accepted_by`, `revoked_at`, `updated_at`, normalized email constraint, pre-workspace bootstrap RLS policies (`membership_self_select`, `workspace_member_select`), co-member profile visibility (`profile_workspace_member_select`), and restricted `private.lookup_invitation_for_acceptance(text)` helper.
3. `supabase/migrations/0003_pending_invitations_for_verified_email.sql` — additive M1 `SECURITY DEFINER` helpers (`private.list_pending_invitations_for_verified_email(text)` and `private.lookup_invitation_for_acceptance_by_id(uuid, text)`) granted solely to `revdesk_runtime` so verified users can list and accept pending invitations even when an initial email link OTP was already consumed or an Auth account already existed.
4. `supabase/migrations/0004_leads_management.sql` — additive M2 Issue #11 columns on `public.leads` (`first_name`, `last_name`, `job_title`, `phone_normalized`), normalized email/phone/source/name constraints, server-side list/filter/duplicate indexes, defensive DML grant to `revdesk_runtime`, and documented down-migration steps.
5. `supabase/manual/runtime-role-template.sql` — manual least-privilege `revdesk_runtime` role setup executed by a privileged administrator outside Git credentials.

Never modify production schema manually or rewrite already-applied migrations. Use deterministic seeds for demo data and separate them from production migrations. See `docs/diagrams/data-model.mmd`.
