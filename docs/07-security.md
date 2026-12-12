# 07 — Security, Privacy, and Threat Model

## Security objectives

Confidentiality between workspaces, integrity of CRM records, controlled access to AI features, and safe handling of public integrations.

## Threats and controls

| Threat | Baseline control | Required test/evidence |
|---|---|---|
| Cross-tenant object access | Workspace membership check, scoped repository queries, RLS | User in workspace A cannot read/update/delete workspace B record by guessed UUID |
| Broken role authorization | Central permission matrix and service checks | Sales rep cannot invite users, change stages, or access team-wide admin functions |
| JWT spoofing/replay | Trusted signature verification, issuer/expiry/algorithm checks, short-lived access tokens | Tampered, expired, wrong-issuer, and wrong-key token rejected |
| Mass assignment | Explicit Pydantic schemas and allow-listed update fields | User cannot set `workspace_id`, `owner_id`, or role through generic patch |
| SQL injection | SQLAlchemy parameterized queries; no string-built SQL from user input | Injection strings treated as data |
| CSV formula injection | Escape dangerous leading characters on exports; validate imports | Exported cells cannot execute formulas when opened in common spreadsheet tools |
| Public API abuse | Key scopes, rate limits, payload size limits, request validation | Rate-limit and invalid-key tests |
| Webhook forgery/replay | HMAC signature, timestamp, event ID, receiver verification docs | Invalid signature/old timestamp rejected by test receiver |
| AI prompt injection | Treat CRM text as untrusted data; delimit context; prohibit tool execution/side effects; human approval | Malicious lead notes cannot trigger sending or data access outside permitted context |
| Sensitive data leakage | Minimize prompt context and logs; provider keys server-side; no raw tokens in logs | Log review and AI provider failure tests |
| Resource exhaustion | Pagination, import caps, AI token limits, request timeouts, rate limits | Boundary tests and load smoke test |
| Secret exposure | `.env` excluded, platform secret store, key rotation procedure | Secret scanning and repository review |

## Authentication

- Use Supabase Auth for credentials and session lifecycle (PKCE flow via `@supabase/ssr` and `apps/web/src/proxy.ts`).
- FastAPI verifies asymmetric JWT signatures (`ES256`/`RS256` allow-listed via `SUPABASE_JWT_ALGORITHMS`) using Supabase JWKS (`SUPABASE_JWKS_URL`) with TTL caching and single-flight refresh once on unknown `kid` for key rotation.
- Validate `iss`, `aud` (`authenticated`), `exp`, `nbf` (when present), and require a valid UUID `sub`.
- If a project uses `HS256`, verify only when `HS256` is explicitly enabled in `SUPABASE_JWT_ALGORITHMS` and `SUPABASE_JWT_SECRET` is configured. Never use `NEXT_PUBLIC_SUPABASE_ANON_KEY` or `SUPABASE_SECRET_KEY` as the JWT secret.
- Never trust the unverified token header `alg` (reject `alg=none` and algorithm confusion) and never decode a JWT without verifying its signature.
- If JWKS or verification keys are unavailable, fail closed with `503`.

## Trusted Email Verification

- **Authoritative source:** Supabase Auth allows authenticated users to modify `user_metadata` via `supabase.auth.updateUser()`. RevDesk **never** reads `user_metadata` for `email_verified`, roles, or authorization decisions (it is used solely for non-authoritative profile display-name defaults).
- **Server-side Auth Admin check:** Standard Supabase Auth JWTs do not include a top-level `email_verified` claim by default (unless injected by a server-controlled Custom Access Token Hook or admin-managed `app_metadata`). Therefore, invitation discovery (`GET /api/v1/invitations/pending`), invitation acceptance (`POST /api/v1/invitations/accept`, `POST /api/v1/invitations/{invitation_id}/accept`), and `GET /api/v1/me` query `GET {SUPABASE_URL}/auth/v1/admin/users/{user_id}` using the server-only `SUPABASE_SECRET_KEY`, verify that the returned user `id` and normalized `email` match the verified JWT principal, and require a valid non-null `email_confirmed_at` timestamp.
- **Fail-closed behavior:**
  - If `SUPABASE_URL` or `SUPABASE_SECRET_KEY` is missing/placeholder, or if the Auth Admin API fails (network error, non-200 HTTP response, or malformed payload), invitation acceptance fails closed with `503` (`email_verification_unavailable`), and `GET /api/v1/me` reports `email_verified: false` with `email_verification_status: "unavailable"`.
  - If `email_confirmed_at` is `null` or the returned user ID / normalized email mismatches the principal, invitation acceptance rejects with `403` (`email_not_verified` or `email_verification_mismatch`).

## Authorization

- Authentication identifies the user; authorization determines what they can do.
- Resolve active membership from PostgreSQL for the requested workspace; never trust `user_metadata` or `X-Workspace-ID` alone.
- Enforce centralized RBAC (`revdesk_api.core.permissions`) in FastAPI dependencies and services: `owner` role is immutable via ordinary member endpoints, admins cannot elevate to `owner` or modify their own role, and invitations cannot grant `owner` and store only SHA-256 `token_hash` digests.
- Scope every repository query to the current workspace.
- Use RLS as defense in depth. Default-deny when tenant context is absent; restrict `SECURITY DEFINER` helpers (such as `private.lookup_invitation_for_acceptance`, `private.list_pending_invitations_for_verified_email`, and `private.lookup_invitation_for_acceptance_by_id`) with pinned `search_path`, non-runtime owner, and `EXECUTE` granted solely to `revdesk_runtime`.

## RLS implementation note

The starter migration uses a transaction-local GUC context (`app.workspace_id`, `app.user_id`) for direct FastAPI/SQLAlchemy database access. The runtime DB role must not own the tables and must not have `BYPASSRLS`. The API must validate JWT and membership before setting context. Set the context inside each transaction with transaction-local semantics. Test pool reuse and missing-context behavior. This design protects against accidental unscoped SQL but does not protect against compromise of a DB credential allowed to set arbitrary tenant context.

## Privacy and AI

- Send only the minimum CRM fields needed for a specific user-triggered AI operation.
- Disclose the configured provider and relevant data handling in the product's privacy page/settings before using real data.
- Do not include credentials, full contact exports, or unrelated workspace records in prompts.
- Avoid storing raw prompts unless necessary for debugging and consented; prefer request metadata and redacted output.
- AI results are suggestions, not verified facts. Show source activity/context and let a user review.
- Do not auto-send messages or autonomously change customer records.

## Pre-production checklist

- [ ] Secrets are rotated and stored only in platform secret managers.
- [ ] CORS allow-lists only the expected web origins.
- [ ] Trusted hosts and HTTPS are configured.
- [ ] Auth, workspace membership, role, and object-level authorization tests pass.
- [ ] RLS policies are enabled and tested for every tenant-owned table.
- [ ] Public endpoints have rate and payload limits.
- [ ] CSV import/export has size, encoding, formula-injection, and validation controls.
- [ ] AI requests have context limits, token caps, timeouts, and human approval.
- [ ] Audit logs contain no secrets or unnecessary PII.
- [ ] Database backup and restore have been tested.
- [ ] Dependency and secret scanning are enabled.
- [ ] Privacy notice and demo-data labeling are accurate.

## Security references

See OWASP API Security Top 10 and Supabase RLS/JWT documentation in `docs/14-references.md`.
