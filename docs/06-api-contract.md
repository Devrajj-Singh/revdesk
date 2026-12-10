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

- `GET /health/live` — process liveness.
- `GET /health/ready` — readiness including database connectivity; do not expose internal credentials or host data.

## Identity and workspaces

- `GET /api/v1/me`
- `GET /api/v1/workspaces`
- `POST /api/v1/workspaces`
- `GET /api/v1/workspaces/{workspace_id}`
- `PATCH /api/v1/workspaces/{workspace_id}`
- `GET /api/v1/workspaces/{workspace_id}/members`
- `POST /api/v1/workspaces/{workspace_id}/invitations`
- `PATCH /api/v1/workspaces/{workspace_id}/members/{user_id}`
- `DELETE /api/v1/workspaces/{workspace_id}/members/{user_id}`

Supabase Auth handles credentials and sessions. FastAPI handles workspace membership and admin-side invitations.

## CRM resources

- `GET|POST /leads`
- `GET|PATCH|DELETE /leads/{lead_id}` (delete means archive in the initial product)
- `POST /leads/{lead_id}/assign`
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
  "name": "Taylor Morgan",
  "email": "taylor@example.test",
  "phone": "+1-555-0100",
  "company_name": "Northstar Studio",
  "source": "website",
  "notes": "Requested a discovery call"
}
```

All example identities and addresses are fictional and reserved for demos.

## Contract governance

FastAPI generates OpenAPI from Pydantic schemas. Review breaking changes, version the API deliberately, and keep `docs/06-api-contract.md` aligned with the generated schema. Generate TypeScript client types from OpenAPI when the API surface stabilizes; do not hand-maintain duplicated request types indefinitely.
