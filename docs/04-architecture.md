# 04 — System Architecture

## 1. Architecture style

A modular monolith with a separately deployed frontend and API. This is intentionally simpler than microservices and is appropriate for a small team/solo portfolio build. Domain modules remain separated in code so they can evolve without premature service decomposition.

## 2. High-level components

- **Next.js web app:** pages, layouts, forms, tables, Kanban pipeline, dashboards, and session-aware UI (`src/proxy.ts` in Next.js 16 handles `@supabase/ssr` session refresh and protected route redirects without acting as backend authorization).
- **Supabase Auth:** user identity, login, email verification, password recovery, PKCE callback exchange, and access-token issuance.
- **FastAPI application:** authoritative business API, independent JWT verification (`ES256`/`RS256` via JWKS with key-rotation refresh, or explicitly configured `HS256` with `SUPABASE_JWT_SECRET`), centralized RBAC authorization, validation, business services, and OpenAPI schema.
- **PostgreSQL:** CRM records, tenant ownership, indexes, constraints, and RLS.
- **AI provider adapter:** server-side interface to one configured LLM provider; no provider credentials in browser.
- **Redis/Celery worker (V1):** durable CSV imports, webhook retries, and other longer-running jobs.
- **Object storage:** not required in MVP because file attachments are out of scope. If later added, use private buckets and short-lived signed URLs.

## 3. Request flow

1. User signs in through Supabase Auth in the Next.js app.
2. Supabase issues an access JWT.
3. Browser/server-side API client sends `Authorization: Bearer <access_token>` to FastAPI.
4. FastAPI verifies JWT signature and standard claims using the project's JWKS (or an appropriate trusted verification method for the configured signing algorithm).
5. FastAPI resolves the requested workspace and verifies that the user is an active member.
6. FastAPI applies role and record-level authorization.
7. Within the database transaction, the API sets transaction-local workspace/user context used by RLS policies.
8. SQLAlchemy queries/updates PostgreSQL; the transaction commits or rolls back.
9. FastAPI returns typed response data; Next.js renders it.

## 4. Authentication and authorization design

- Supabase Auth is the identity provider; do not build password storage or custom password flows.
- FastAPI independently verifies every bearer token; do not trust user ID or role values supplied by the browser.
- Membership and role are stored in RevDesk tables, not mutable user metadata.
- Each request includes a workspace context (workspace ID/path). The API verifies membership before using it.
- Role checks and object-level checks are applied in service/dependency layers.
- The app's PostgreSQL runtime role must not be a superuser, table owner, or `BYPASSRLS` role. Use a dedicated least-privilege database role; migrations use a separate privileged connection. A role template is provided at `supabase/manual/runtime-role-template.sql`; it is a manual template with a placeholder password, not an automatically applied migration.
- RLS is a second enforcement layer and must fail closed when context is missing.
- Do not expose Supabase secret/service credentials in the browser. Administrative Supabase operations, such as invitations, run only on the server.

## 5. Multi-tenant database context

Every tenant-owned table has `workspace_id`. Before a tenant query, the API starts a transaction, validates membership, and sets transaction-local context with PostgreSQL `set_config('app.workspace_id', '<uuid>', true)` and `set_config('app.user_id', '<uuid>', true)`. This context must be set per transaction/request, never as a persistent connection-session setting. Connection-pool reuse must not leak tenant context.

For pre-workspace bootstrap operations (`GET /api/v1/workspaces`, `GET /api/v1/me`), FastAPI sets `app.user_id` and explicitly clears `app.workspace_id` (`''`), allowing `membership_self_select` and `workspace_member_select` (`0002_identity_workspace_security.sql`) to return only the caller's own active memberships without exposing other workspaces. Once `app.workspace_id` is set for a workspace-scoped request, `private.current_workspace_id() is null` evaluates to false so tenant queries remain strictly confined to that single workspace. Invitation token acceptance uses a minimal, `search_path`-pinned `SECURITY DEFINER` function (`private.lookup_invitation_for_acceptance`) restricted to `revdesk_runtime` solely to resolve `workspace_id` by SHA-256 token hash before locking and accepting the invitation inside a workspace-scoped transaction.

RLS policies use helper functions reading the transaction-local settings and compare them with each row's `workspace_id`. This custom GUC-based pattern is defense in depth against accidental unscoped repository queries; the backend must still authenticate and authorize the user. It is not a substitute for validating membership, and it does not protect against an attacker who has stolen the privileged DB credential and can freely set the GUC. The runtime DB credential must remain server-only and narrowly privileged.

Alternative: direct Supabase Data API access with Supabase JWT claims and `auth.uid()`-based RLS. Do not mix the two patterns casually. The selected baseline is FastAPI + SQLAlchemy with the custom transaction context because the API owns business rules.

## 6. Frontend rendering

- Use Next.js App Router.
- Prefer Server Components for route shells and initial read-only data where the session model permits.
- Use Client Components for interactive tables, forms, Kanban drag/drop, local filters, and browser APIs.
- Keep API access behind a typed client module; centralize base URL, auth token retrieval, error normalization, and request IDs.
- Do not duplicate business rules in the browser.
- Use optimistic updates only where rollback behavior is clear; otherwise revalidate after server success.

## 7. Backend module boundaries

- `auth`: JWT verification and current principal.
- `workspaces`: workspace lifecycle and memberships.
- `leads`: lead CRUD, assignment, conversion, import.
- `companies`: company records.
- `contacts`: contact records.
- `deals`: deal lifecycle and pipeline stages.
- `activities`: immutable chronology of interactions/system events.
- `tasks`: reminders and assignments.
- `analytics`: read models and aggregates.
- `ai`: context assembly, prompt templates, structured output, provider adapter, usage limits.
- `integrations`: API keys, public lead intake, webhook endpoints and deliveries (V1).
- `audit`: append-only audit events.

## 8. Transaction boundaries

- Lead conversion: one transaction creating company/contact/deal where appropriate, marking lead converted, and writing activity/audit events.
- Deal stage update: update stage and record activity/audit in one transaction.
- Task completion: update task and write activity/audit when relevant.
- CSV import: validate first, then write in batches in one job with row-level error results; large import processing is asynchronous in V1.

## 9. Background work

MVP can perform small bounded CSV imports synchronously. V1 introduces Redis + Celery for imports, webhook delivery/retries, and possibly long-running analytics exports. Jobs must be idempotent, observable, retry-bounded, and safe to execute more than once. Do not use in-process background tasks for work that must survive process restarts.

## 10. Deployment topology

- Next.js web on a managed Node-compatible host.
- FastAPI API in a container on a managed container platform.
- Supabase project for Auth and PostgreSQL.
- Redis managed service only when the V1 worker launches.
- Separate development, preview/staging, and production Supabase projects where feasible.
- TLS at all public boundaries, secrets configured in platform secret stores, and database access restricted to API/worker services.

## 11. Architecture diagram

See `docs/diagrams/system-context.mmd`, `docs/diagrams/lead-intake-sequence.mmd`, and `docs/diagrams/lead-conversion-sequence.mmd`.
