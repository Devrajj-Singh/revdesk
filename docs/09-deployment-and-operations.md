# 09 — Deployment and Operations

## Environments

- **Local:** local Next.js, FastAPI, and a development Supabase project or local Supabase stack.
- **Preview/staging:** separate auth/database project from production; use synthetic data only.
- **Production demo:** deployed web and API with synthetic demo workspace and clearly labelled sample data.

Never use copied real customer or freelancer-client data as demo seed data.

## Configuration

- Use `.env.example` to document variable names only.
- Keep web-public Supabase URL and publishable/anon key limited to the frontend as intended by Supabase.
- Keep `DATABASE_URL` (using the least-privilege `revdesk_runtime` role), `SUPABASE_SECRET_KEY`, `SUPABASE_JWT_SECRET`, AI provider keys, signing/encryption keys, and Redis credentials backend-only.
- Use separate credentials for migrations/admin scripts and runtime access (`revdesk_runtime` must not own tables or hold `BYPASSRLS`).
- Configure Supabase Auth Redirect URLs for every environment (`/auth/callback`, `/auth/reset-password`, `/invitations/accept`).
- Rotate any secret that is accidentally committed; deleting it from the latest commit is not enough.

## Runtime services

- Web: Next.js deployment on a managed platform.
- API: Docker image deployed to managed container hosting.
- Data/Auth: Supabase PostgreSQL and Auth.
- Queue: managed Redis + Celery worker only in V1.

## Health and logs

- `/health/live`: process is running.
- `/health/ready`: app can reach required dependencies.
- Emit structured JSON logs with request ID, route, status, duration, and safe actor/workspace identifiers.
- Redact bearer tokens, cookies, secret values, passwords, and prompt payloads.
- Monitor API 5xx, p95 latency, DB pool saturation, failed imports, AI error/timeout rate, and webhook retry backlog.

## Database operations

- Use Alembic/Supabase migrations as the source of truth; choose one authoritative migration workflow. Baseline recommendation: Supabase SQL migrations own schema; Alembic may be omitted initially to avoid dual migration ownership.
- Apply migrations to staging before production.
- Verify backup policy and perform a restore drill before real data use.
- Do not run migrations automatically on every application startup.

## Release procedure

1. Merge a reviewed PR to the release branch/main.
2. CI must pass lint, typing, unit, integration, and security checks.
3. Deploy API and web to staging.
4. Apply pending migrations.
5. Run smoke tests and the golden-path E2E test.
6. Promote the same build to demo/production.
7. Verify health endpoints, login, workspace loading, and one CRM workflow.
8. Record release notes and rollback instructions.

## Rollback

- Prefer backward-compatible migrations (expand, deploy, migrate data, contract later).
- Keep previous API/web images available for rollback.
- Do not reverse destructive database migrations blindly; restore from a verified backup or deploy a forward-fix.

## Demo reliability

- Use deterministic seeded records and predictable credentials managed securely.
- Reset demo data through a controlled seed/reset script, never by exposing an admin endpoint publicly.
- Label all names, emails, amounts, companies, and analytics as sample data.
