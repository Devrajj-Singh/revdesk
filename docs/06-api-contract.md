# 06 — API Contract (Baseline)

Base path: `/api/v1`  
Format: JSON  
Authentication: `Authorization: Bearer <Supabase access JWT>` for protected endpoints.  
Workspace selection: `X-Workspace-ID: <uuid>` or a workspace-scoped path; the API must validate membership. Never trust the header alone.

## Conventions

- UUIDs for resource IDs.
- UTC ISO-8601 timestamps.
- Pagination: `limit` (default 25, max 100), `cursor` or `page` consistently across list endpoints. Choose cursor pagination for activity streams; offset pagination is acceptable for bounded CRM tables.
- Filtering and sorting are server-side and allow-listed.
- Errors follow a consistent envelope: `{ "error": { "code": "...", "message": "...", "request_id": "...", "details": [] } }`.
- Use `201` for creates, `200` for reads/updates, `204` for deletes where applicable, `401` unauthenticated, `403` forbidden, `404` absent or intentionally concealed, `409` conflict, `422` validation, `429` rate limited.
- Use idempotency keys for operations that may be retried and create duplicate side effects.

## Health

- `GET /health` (alias `/health/live`) — process liveness without external DB dependency.
- `GET /ready` (alias `/health/ready`) — readiness reporting configuration, PostgreSQL `SELECT 1` connectivity, and JWT verification setup; returns `503` in `staging`/`production` when required dependencies are unavailable.
- `GET /api/v1/health` — API v1 router health.

## Identity, workspaces, and invitations (M1)

- `GET /api/v1/me` — verified principal, authoritative `email_verified` + `email_verification_status` (`verified` | `unverified` | `unavailable`), synced `profiles` row, and active workspace memberships.
- `PATCH /api/v1/me` — update own `display_name` / `avatar_url` (never roles).
- `GET /api/v1/workspaces` — list active workspaces for the authenticated user.
- `POST /api/v1/workspaces` — atomically create workspace and owner membership (`201 Created`, `409` on duplicate slug).
- `GET /api/v1/workspaces/{workspace_id}` — workspace detail (requires active membership; validates optional `X-Workspace-ID` header match).
- `PATCH /api/v1/workspaces/{workspace_id}` — update workspace `name` / `default_currency` (`owner`/`admin` only).
- `GET /api/v1/workspaces/{workspace_id}/members` — list workspace members with co-member profile fields.
- `PATCH /api/v1/workspaces/{workspace_id}/members/{user_id}` — update non-owner member role or `active`/`suspended` status (`owner`/`admin` only; owner immutable, no self-role-change).
- `DELETE /api/v1/workspaces/{workspace_id}/members/{user_id}` — remove non-owner member (`204 No Content`, `owner`/`admin` only).
- `GET /api/v1/workspaces/{workspace_id}/invitations` — list workspace invitations (`owner`/`admin` only; never returns `token_hash`).
- `POST /api/v1/workspaces/{workspace_id}/invitations` — create hashed-token invitation (`admin`/`manager`/`sales_rep` only, `409` on duplicate active pending invite) and dispatch via Supabase Auth (`502` + rollback if dispatch fails).
- `POST /api/v1/workspaces/{workspace_id}/invitations/{invitation_id}/revoke` (alias `DELETE .../invitations/{invitation_id}`) — revoke a pending invitation (`owner`/`admin` only).
- `POST /api/v1/workspaces/{workspace_id}/invitations/{invitation_id}/resend` — expire a pending/expired invitation and issue a fresh token + Auth email (`201 Created`, `owner`/`admin` only; never reuses expired tokens).
- `GET /api/v1/invitations/pending` — list non-expired pending invitations matching the authoritatively verified Auth email (`503` if Auth Admin verification unavailable, `403` if unconfirmed/mismatched).
- `POST /api/v1/invitations/accept` — accept invitation using `{ "token": "..." }`; requires authoritative Supabase Auth Admin confirmation (`email_confirmed_at` non-null and matching `id`/`email`, failing closed with `503` if Auth Admin verification is unconfigured/unavailable and `403` if unconfirmed or mismatched), pending/unexpired/non-revoked state, and non-conflicting membership.
- `POST /api/v1/invitations/{invitation_id}/accept` — accept a pending invitation by ID when it matches the authoritatively verified Auth email (same strict verification, expiry, email match, and single-use guarantees).

Supabase Auth handles credentials and sessions. FastAPI handles JWT verification, workspace membership, RBAC, and admin-side invitations.

## CRM resources

### Lead Management (M2 Issue #11 — workspace-scoped)

All Lead endpoints require valid bearer authentication and verified active membership in `{workspace_id}` via `get_workspace_context` (with transaction-local PostgreSQL RLS context).

- `GET /api/v1/workspaces/{workspace_id}/leads` — server-side list/search/filter/sort/paginate leads (`owner`/`admin`/`manager` read all workspace leads; `sales_rep` reads only leads assigned to or created by them).
  - Query parameters:
    - `search` (`max_length=120`, matches `full_name`, `email`, `phone`, `company_name`, `job_title`, escaping `LIKE` wildcards)
    - `status` (`new` | `working` | `qualified` | `unqualified` | `converted`)
    - `source` (`manual` | `website` | `inbound` | `referral` | `outbound` | `event` | `partner` | `api` | `csv_import` | `other`)
    - `assigned_to` (`uuid`) and/or `unassigned` (`bool`)
    - `created_from` / `created_to` (`ISO-8601 datetime`, `422 invalid_date_range` if `created_from > created_to`)
    - `include_archived` (`bool`, default `false`)
    - `sort_by` (`created_at` | `updated_at` | `full_name` | `company_name` | `status` | `source`, default `created_at`)
    - `sort_dir` (`asc` | `desc`, default `desc`)
    - `page` (`1..10000`, default `1`), `page_size` (`1..100`, default `25`)
  - Returns `{ items, total, page, page_size, total_pages }`.
- `POST /api/v1/workspaces/{workspace_id}/leads` — create lead (`201 Created`); returns `{ lead, duplicate_candidates }`. Requires `RECORDS_CREATE`, rejects `status="converted"` (`422`), validates `assigned_to` is an active workspace member (`422 invalid_assignee`) and requires `LEADS_ASSIGN` (`owner`/`admin`/`manager`) when assigning to someone else, never auto-merges duplicates.
- `POST /api/v1/workspaces/{workspace_id}/leads/duplicate-check` — preflight duplicate check for `{ email?, phone?, exclude_lead_id? }` returning non-archived workspace matches with `matched_on: ("email" | "phone")[]` and `accessible` boolean (masks teammate PII when caller is `sales_rep`).
- `GET /api/v1/workspaces/{workspace_id}/leads/{lead_id}` — lead detail + workspace duplicate candidates (`403` for `sales_rep` on unowned teammate lead, `404` if missing/other workspace).
- `PATCH /api/v1/workspaces/{workspace_id}/leads/{lead_id}` — update lead fields, enforce status transitions (`422 invalid_status_transition` / `lead_already_converted`), validate `assigned_to` changes (`403` without `LEADS_ASSIGN`, `422 invalid_assignee`), reject edits to archived leads (`409 lead_archived`). Returns `{ lead, duplicate_candidates }`.
- `POST /api/v1/workspaces/{workspace_id}/leads/{lead_id}/assign` — assign/reassign or unassign (`assigned_to: null`) lead (`LEADS_ASSIGN`: `owner`/`admin`/`manager` only; `422 invalid_assignee` for non-members/suspended users; `409 lead_archived` if archived).
- `POST /api/v1/workspaces/{workspace_id}/leads/{lead_id}/archive` (alias `DELETE /api/v1/workspaces/{workspace_id}/leads/{lead_id}`) — soft-archive lead by setting `archived_at` while preserving historical database records (`409 lead_archived` if already archived).

### Planned future CRM endpoints (M2 #12–#14+)
- `POST /leads/{lead_id}/convert`
- `POST /leads/import/preview`
- `POST /leads/import/commit`
- `GET /leads/export`
- `GET|POST /contacts`; `GET|PATCH /contacts/{contact_id}`
- `GET|POST /companies`; `GET|PATCH /companies/{company_id}`
- `GET|POST /deals`; `GET|PATCH /deals/{deal_id}`
- `PATCH /deals/{deal_id}/stage`
- `GET|POST /tasks`; `GET|PATCH /tasks/{task_id}`
- `GET|POST /activities`; `GET /activities/{activity_id}`
- `GET /dashboard/summary`
- `GET /dashboard/pipeline`
- `GET /dashboard/lead-sources`
- `GET /dashboard/recent-activity`

## AI endpoints (V1)

- `POST /leads/{lead_id}/ai-summary`
- `POST /leads/{lead_id}/follow-up-draft`
- `GET /ai/generations/{generation_id}`

Do not return raw provider credentials or internal prompts. Enforce per-user/workspace rate and token budgets.

## Integrations (V1)

- `POST /integrations/api-keys`; `GET /integrations/api-keys`; `DELETE /integrations/api-keys/{id}`
- `POST /public/lead-intake/{public_key}` (API-key authenticated, scoped, rate-limited)
- `POST /integrations/webhooks`; `GET /integrations/webhooks`; `PATCH /integrations/webhooks/{id}`
- `GET /integrations/webhooks/{id}/deliveries`

Webhook event envelope includes unique `event_id`, `event_type`, `created_at`, and minimal payload. Sign using HMAC-SHA256; include timestamp to reduce replay risk; retry with bounded exponential backoff; store attempt metadata without exposing secrets.

## Example lead create payload

```json
{
  "first_name": "Taylor",
  "last_name": "Morgan",
  "email": "taylor@example.test",
  "phone": "+1-555-0100",
  "company_name": "Northstar Studio",
  "job_title": "VP Marketing",
  "source": "website",
  "notes": "Requested a discovery call"
}
```

All example identities and addresses are fictional and reserved for demos.

## Contract governance

FastAPI generates OpenAPI from Pydantic schemas. Review breaking changes, version the API deliberately, and keep `docs/06-api-contract.md` aligned with the generated schema. Generate TypeScript client types from OpenAPI when the API surface stabilizes; do not hand-maintain duplicated request types indefinitely.
