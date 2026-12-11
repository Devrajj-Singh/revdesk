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

### Milestone M1+ (when Auth and PostgreSQL are wired)

1. Create a disposable Supabase development project or local Supabase stack.
2. Populate `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_SECRET_KEY`, and `DATABASE_URL` in local `.env` / `.env.local` files.
3. Apply migrations in `supabase/migrations/` to the disposable development database.
4. Configure Supabase Auth redirect URLs for local web (`http://localhost:3000/**`) and deployed preview.

## Continuous integration (`.github/workflows/ci.yml`)

GitHub Actions runs on every pull request and push to `main` with two independent jobs:

- **`api`**: `uv sync --locked`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest`.
- **`web`**: `pnpm install --frozen-lockfile`, `pnpm lint`, `pnpm typecheck`, `pnpm format:check`, `pnpm build`.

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
