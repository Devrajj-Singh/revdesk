# RevDesk

**AI-Powered CRM & Revenue Operations Workspace**

RevDesk is a multi-tenant B2B CRM for small agencies, consultancies, and service businesses. It centralizes leads, contacts, companies, deals, sales activities, tasks, and pipeline analytics, with human-reviewed AI assistance for lead summaries and follow-up drafting.

> **Project status:** Milestone M1 (Identity, Workspaces & Tenant Security) implemented on top of M0 (`apps/web` Supabase Auth/workspaces UI, `apps/api` JWT verification/RBAC/workspaces/invitations, and PostgreSQL RLS tests; CRM records start in M2+). All sample organizations, contacts, deal values, analytics, and outcomes in future demos must be clearly labelled fictional/demo data.

## Product goals

- Provide a focused CRM that is easier to adopt than a large enterprise suite.
- Support multiple business workspaces with strict tenant isolation.
- Make the core lead-to-deal workflow work from UI through API to PostgreSQL.
- Add useful, reviewable AI assistance without allowing autonomous external communication.
- Demonstrate production-minded engineering: authorization, auditability, tests, deployment, and documentation.

## Core workflow

1. A lead enters through the CRM UI, CSV import, or the public lead-intake API.
2. A permitted team member assigns and qualifies the lead.
3. The lead is converted into a contact and optionally linked to a company and deal.
4. The team tracks tasks, calls, meetings, notes, and stage changes.
5. AI can summarize the lead's permitted CRM history and draft a follow-up for human review.
6. Pipeline and activity analytics update from persisted business records.

## Repository map

```text
revdesk/
├── apps/
│   ├── web/                    # Next.js App Router frontend (M0 foundation)
│   └── api/                    # FastAPI modular monolith backend (M0 foundation)
├── supabase/
│   ├── manual/                 # Least-privilege runtime DB role template
│   └── migrations/             # PostgreSQL schema and RLS migrations
├── docs/
│   ├── diagrams/               # Mermaid architecture, data and sequence diagrams
│   ├── decisions/              # Architecture Decision Records (ADRs)
│   └── ...                     # PRD, API, security, testing, roadmap, runbooks
├── .github/
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/              # Active GitHub Actions CI (ci.yml)
├── .env.example
├── .gitignore
└── README.md
```

## Technology baseline

- **Web:** Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui.
- **API:** Python, FastAPI, Pydantic, SQLAlchemy 2.x, Alembic.
- **Data:** Supabase-managed PostgreSQL; Supabase Auth for identity.
- **AI:** provider adapter calling an OpenAI-compatible chat-completions API; provider selected by environment configuration.
- **Async jobs:** Redis + Celery when reliable background processing is introduced.
- **Quality:** Pytest, Playwright, Ruff, mypy, ESLint, TypeScript checks.
- **Delivery:** Docker, GitHub Actions, managed app hosting, Supabase.

The architecture and integration decisions are documented in `docs/04-architecture.md` and ADRs. Do not add a service just because it is popular; add it when the requirements need it.

## Project tracking

The full phase plan is in [docs/11-roadmap-and-backlog.md](docs/11-roadmap-and-backlog.md).

Phase tracker issues:
- [M0 — Repository & Engineering Foundation](https://github.com/Devrajj-Singh/revdesk/issues/32)
- [M1 — Identity, Workspaces & Tenant Security](https://github.com/Devrajj-Singh/revdesk/issues/33)
- [M2 — Core CRM Records & Pipeline](https://github.com/Devrajj-Singh/revdesk/issues/34)
- [M3 — Sales Activities, Tasks & CSV](https://github.com/Devrajj-Singh/revdesk/issues/35)
- [M4 — Analytics & Product Polish](https://github.com/Devrajj-Singh/revdesk/issues/36)
- [M5 — Human-Reviewed AI Assistance](https://github.com/Devrajj-Singh/revdesk/issues/37)
- [M6 — API Integrations & Background Processing](https://github.com/Devrajj-Singh/revdesk/issues/38)
- [M7 — Deployment, Security Review & Portfolio Release](https://github.com/Devrajj-Singh/revdesk/issues/39)

Work sequentially. Pick an implementation issue from the current phase, create a short-lived branch using the issue number, and link the issue in the pull request. The `milestone:M0` through `milestone:M7` labels group issues by phase.

## Local setup & quality checks (M0)

Both `apps/web` and `apps/api` run locally without paid services or live Supabase/AI credentials during Milestone M0. See [docs/13-local-setup-and-github.md](docs/13-local-setup-and-github.md), [apps/web/README.md](apps/web/README.md), and [apps/api/README.md](apps/api/README.md) for full Windows/macOS/Linux instructions and troubleshooting.

- **Prerequisites:** Git, Node.js LTS, `pnpm`, Python 3.12+, and `uv`.
- **Environment:** Copy `.env.example` to `.env` (or app-specific `.env.local` / `.env` files) without committing secrets.
- **API (`apps/api`):**
  ```powershell
  cd apps/api
  uv sync --locked
  uv run uvicorn revdesk_api.main:app --reload --port 8000
  ```
- **Web (`apps/web`):**
  ```powershell
  cd apps/web
  pnpm install --frozen-lockfile
  pnpm dev
  ```
- **Quality gates:**
  - API: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest`
  - Web: `pnpm lint`, `pnpm typecheck`, `pnpm format:check`, `pnpm build`

## Start here

1. Read `docs/00-product-brief.md` and `docs/01-product-requirements.md`.
2. Read `docs/04-architecture.md`, `docs/05-data-model.md`, and `docs/07-security.md` before writing database or authentication code.
3. Follow `docs/11-roadmap-and-backlog.md` in milestone order.
4. Bootstrap the web and API apps using `apps/web/README.md` and `apps/api/README.md`.
5. Apply migrations in `supabase/migrations/` to a disposable development project first.

## Development principles

- Keep business rules in FastAPI services, not only in the UI.
- Every tenant-owned row has a `workspace_id` and must be workspace-scoped.
- Every protected API request validates the Supabase JWT, membership, role, and object-level permissions.
- The browser never receives database credentials, Supabase secret keys, provider keys, or webhook signing secrets.
- All AI outputs are advisory and require human approval before an external action.
- Write tests for allow **and deny** paths, particularly cross-workspace access.
- Use migrations for schema changes; never edit production schema manually.

## Current limitations / explicit non-goals

The first release is not a replacement for Salesforce or HubSpot. It does not include a full marketing automation suite, bulk email campaign delivery, telephony, accounting, invoicing, payment processing, custom report builders, mobile native apps, or autonomous AI sales agents. See [docs/02-scope-and-release-plan.md](docs/02-scope-and-release-plan.md).

## Project Catalog packages

Indicative portfolio packages are documented in [docs/12-portfolio-and-catalog.md](docs/12-portfolio-and-catalog.md). Prices are for bounded implementations with explicit limits, not unlimited enterprise custom development. Hosting, paid third-party services, large migrations, and scope additions are separately quoted.

## License

This project is licensed under the [MIT License](LICENSE). Third-party names, logos, brands, and assets remain the property of their respective owners.
