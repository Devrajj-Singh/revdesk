# RevDesk API (`apps/api`)

FastAPI modular monolith backend for RevDesk, managed with `uv` and validated with Pydantic Settings, Ruff, mypy, and Pytest.

## Prerequisites

- **Python** 3.12+ (3.13 tested)
- **uv** (`0.13+`)

Install `uv` on Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# Or via pip:
pip install --user uv
```

If `uv` is installed via `pip --user` and not yet on your `PATH`, add your Python user scripts directory (for example `%APPDATA%\Python\Python313\Scripts`) or `%USERPROFILE%\.local\bin` to your user `PATH` and open a new terminal.

## Bootstrap reference & architecture notes

Originally bootstrapped with:

```bash
cd apps/api
uv init --package --name revdesk-api
uv add fastapi "uvicorn[standard]" pydantic pydantic-settings sqlalchemy asyncpg alembic PyJWT cryptography httpx
uv add --dev pytest pytest-asyncio ruff mypy
```

Add Redis/Celery only when the background-job milestone (M6/V1) begins:

```bash
uv add redis celery
```

Keep route handlers thin. Put business rules in services, persistence in repositories, request/response validation in Pydantic schemas, and permission checks in reusable dependencies/services. Use SQLAlchemy sessions with explicit transaction boundaries. Every tenant-scoped request must establish a validated workspace context inside the same database transaction in which tenant data is queried.

## Current M0 structure

```text
src/revdesk_api/
├── main.py                      # FastAPI app factory, middleware, error handlers
├── core/
│   ├── config.py                # Pydantic Settings & environment validation
│   ├── exceptions.py            # Standard ErrorResponse envelope handlers
│   ├── logging.py               # Structured JSON logging with request_id & redaction
│   └── security.py              # M0 secret redaction helpers (JWT deferred to M1)
├── api/v1/
│   ├── router.py                # Versioned /api/v1 router
│   └── endpoints/
│       └── health.py            # /health, /ready, /api/v1/health
├── dependencies/                # M1+ auth, workspace, permission dependencies
├── db/                          # M1+ SQLAlchemy async engine/session & base
├── models/                      # M1+ ORM models
├── schemas/                     # Shared error & health Pydantic schemas
├── repositories/                # M1+ workspace-scoped repositories
├── services/                    # M1+ domain services
└── integrations/                # M1+/M5 JWKS & LLM provider adapters

tests/
├── conftest.py
├── unit/                        # Config validation & redaction tests
├── integration/                 # Health, readiness, CORS, error envelope tests
└── security/                    # HTTP security headers & trusted host tests
```

## M0 endpoints

- `GET /health` — Process liveness check; requires no external database or Supabase connection.
- `GET /ready` — Readiness report explicitly listing `configuration: ok`, `database: not_implemented`, and `auth: not_implemented` for M0.
- `GET /api/v1/health` — Confirms the versioned `/api/v1` router is mounted.
- `GET /docs` / `GET /openapi.json` — Enabled when `APP_ENV` is `development` or `test`, and disabled in `production`.

## Environment setup

Copy `apps/api/.env.example` to `apps/api/.env` (or use the root `.env`):

```powershell
Copy-Item .env.example .env
```

- **Active in M0:** `APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `WEB_ORIGIN`, `LOG_LEVEL`, `TRUSTED_HOSTS`.
- **Optional until M1+:** `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_SECRET_KEY` (required in M1 for authoritative server-side email verification and Auth invitation dispatch; fails closed with `503` on invitation acceptance if unconfigured), `DATABASE_URL`, `REDIS_URL`, and `AI_*`. The M0 `/health` endpoint and unit tests run without live Supabase, PostgreSQL, Redis, or AI provider credentials.

## Local commands

Run all commands from `apps/api`:

```powershell
# Sync locked virtual environment
uv sync --locked

# Start API server (http://localhost:8000)
uv run uvicorn revdesk_api.main:app --reload --port 8000

# Quality checks & tests
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest
```

## Troubleshooting (Windows & uv)

- **`uv` command not found:** Open a new terminal after installation or add `%USERPROFILE%\.local\bin` (or `%APPDATA%\Python\Python313\Scripts`) to your `PATH`.
- **Startup fails with `WEB_ORIGIN` or `API_V1_PREFIX` validation error:** Ensure `WEB_ORIGIN` uses `http://` or `https://` (e.g., `http://localhost:3000`) and `API_V1_PREFIX` starts with `/` (e.g., `/api/v1`).
- **`Invalid Host header` (400):** Include the request hostname in `TRUSTED_HOSTS` (default: `localhost,127.0.0.1`).
