# 13 — GitHub and Local Setup Checklist

## Suggested repository settings

- Repository name: `revdesk`.
- Description: `Multi-tenant B2B CRM and revenue operations SaaS with AI-assisted lead workflows, sales pipelines, analytics, and integrations.`
- Suggested topics: `nextjs`, `react`, `typescript`, `fastapi`, `python`, `postgresql`, `supabase`, `crm`, `saas`, `ai-integration`, `b2b`.
- Keep private while credentials, experimental work, and demo data are being configured. Make it public only after secret scanning, license decision, synthetic-data review, and README cleanup.
- Do not add a license until choosing the intended reuse rights.

## First GitHub push

After extracting this starter pack:

```bash
cd revdesk
git init
git add .
git commit -m "docs: establish RevDesk product and architecture baseline"
git branch -M main
git remote add origin https://github.com/<YOUR-USERNAME>/revdesk.git
git push -u origin main
```

If the GitHub repo was created with a README or license, reconcile it before pushing rather than force-pushing over it.

## Prerequisites & tool installation (Windows / macOS / Linux)

1. **Git**: Install Git for Windows (or system package manager) with LF line endings preserved per `.editorconfig`.
2. **Node.js LTS** (v20+ / v24+): Install from nodejs.org or `winget install OpenJS.NodeJS.LTS`.
3. **pnpm**: Enable via `corepack enable` or `npm install -g pnpm`.
4. **Python 3.12+** (3.13 tested): Install from python.org or `winget install Python.Python.3.13`.
5. **uv**:
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` (or `pip install --user uv`).
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

## Local bootstrap order

### Milestone M0 (current foundation — no paid services or DB required)

1. **Configure environment templates (optional in M0, required for M1+):**
   - Root template: `.env.example` (documents which variables are active in M0 vs deferred to M1+/M5/M6).
   - App-specific templates: `apps/web/.env.example` -> `apps/web/.env.local` and `apps/api/.env.example` -> `apps/api/.env`.
   - Never commit `.env`, `.env.local`, or real credentials. Never put server secrets in `NEXT_PUBLIC_*` variables.
2. **Install & verify the FastAPI backend (`apps/api`):**
   ```powershell
   cd apps/api
   uv sync --locked
   uv run ruff check .
   uv run ruff format --check .
   uv run mypy src
   uv run pytest
   ```
3. **Install & verify the Next.js frontend (`apps/web`):**
   ```powershell
   cd apps/web
   pnpm install --frozen-lockfile
   pnpm lint
   pnpm typecheck
   pnpm format:check
   pnpm build
   ```
4. **Run both applications locally (two terminals):**
   - Terminal 1 (`apps/api`):
     ```powershell
     uv run uvicorn revdesk_api.main:app --reload --port 8000
     ```
     Verify `http://localhost:8000/health`, `http://localhost:8000/ready`, `http://localhost:8000/api/v1/health`, and `http://localhost:8000/docs`.
   - Terminal 2 (`apps/web`):
     ```powershell
     pnpm dev
     ```
     Open `http://localhost:3000` and confirm the Live System Status panel shows the FastAPI backend as Connected.

### Milestone M1+ / M2+ (Auth, PostgreSQL RLS, Workspaces, and Leads)

1. Create a disposable Supabase development project (or local Supabase stack) and enable Email auth with confirmation enabled.
2. In Supabase Auth **URL Configuration**, set Site URL to `http://localhost:3000` and add Redirect URLs (use wildcards on routes that carry query parameters such as `?next=` or `?token=`):
   - `http://localhost:3000/auth/callback*`
   - `http://localhost:3000/auth/reset-password*`
   - `http://localhost:3000/invitations/accept*`
3. Apply migrations in strict order to the disposable development database:
   - `supabase/migrations/0001_revdesk_schema.sql`
   - `supabase/migrations/0002_identity_workspace_security.sql`
   - `supabase/migrations/0003_pending_invitations_for_verified_email.sql`
   - `supabase/migrations/0004_leads_management.sql`
   - `supabase/manual/runtime-role-template.sql` (after replacing `REPLACE_WITH_A_LONG_RANDOM_SECRET_OUTSIDE_GIT` with a generated password outside Git).
4. Configure local `.env` / `.env.local` files:
   - `apps/web/.env.local`: `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`.
   - `apps/api/.env`: `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWT_AUDIENCE`, `SUPABASE_JWT_ALGORITHMS`, `SUPABASE_SECRET_KEY` (required on the API server for Auth Admin email confirmation checks via `GET /auth/v1/admin/users/{id}` and invitation dispatch — never expose to the browser; if unconfigured or unreachable, invitation acceptance fails closed with `503` and `/api/v1/me` reports `email_verification_status: "unavailable"`), and `DATABASE_URL` pointing to `revdesk_runtime`.
5. Run real PostgreSQL RLS tests locally against a disposable PostgreSQL 16 instance (matching CI):
   ```powershell
   $env:TEST_DATABASE_ADMIN_URL = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/postgres"
   cd apps/api
   uv run pytest -v
   ```

## Continuous integration (`.github/workflows/ci.yml`)

GitHub Actions runs on every pull request and push to `main` with two independent jobs:

- **`api`**: starts a `postgres:16` service container, runs `uv sync --locked`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, and `uv run pytest` (including `tests/security/test_postgres_rls.py` against real PostgreSQL).
- **`web`**: `pnpm install --frozen-lockfile`, `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm format:check`, and `pnpm build`.

No production secrets are required to pass CI.

## Troubleshooting

- **`uv` not recognized in PowerShell:** Ensure `%USERPROFILE%\.local\bin` or `%APPDATA%\Python\Python313\Scripts` is in your User `PATH`, then restart the terminal.
- **PowerShell execution policy blocks `pnpm`:** Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or use `pnpm.cmd`.
- **`pnpm` network errors fetching package manager version:** If your network resets connections to `registry.npmjs.org`, use `--config.manage-package-manager-versions=false` (and `--config.verify-deps-before-run=false` for local script runs after installing).
- **CORS error in browser on `http://localhost:3000`:** Verify `WEB_ORIGIN=http://localhost:3000` in `apps/api/.env` (or root `.env`) and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in `apps/web/.env.local`.

## GitHub Projects board

Use a Kanban board with: `Backlog`, `Ready`, `In Progress`, `Review`, `Blocked`, `Done`. Group views by Milestone and Area. Add priority, size, milestone, and target release fields.

## Branch protection

Before active development with collaborators, protect `main`: require pull requests, passing CI, resolved conversations, and no force pushes. For solo development, still use pull requests for security-sensitive or schema changes to preserve review history.
