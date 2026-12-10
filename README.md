# RevDesk

**AI-Powered CRM & Revenue Operations Workspace**

RevDesk is a multi-tenant B2B CRM for small agencies, consultancies, and service businesses. It centralizes leads, contacts, companies, deals, sales activities, tasks, and pipeline analytics, with human-reviewed AI assistance for lead summaries and follow-up drafting.

> **Project status:** Product definition and architecture baseline. Implementation has not started. All sample organizations, contacts, deal values, analytics, and outcomes in the demo must be clearly labelled fictional/demo data.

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
│   ├── web/                    # Next.js frontend (create during bootstrap)
│   └── api/                    # FastAPI backend (create during bootstrap)
├── supabase/
│   └── migrations/             # PostgreSQL schema and RLS migrations
├── docs/
│   ├── diagrams/               # Mermaid architecture, data and sequence diagrams
│   ├── decisions/              # Architecture Decision Records (ADRs)
│   └── ...                     # PRD, API, security, testing, roadmap, runbooks
├── .github/                    # Issue and pull-request templates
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

The first release is not a replacement for Salesforce or HubSpot. It does not include a full marketing automation suite, bulk email campaign delivery, telephony, accounting, invoicing, payment processing, custom report builders, mobile native apps, or autonomous AI sales agents. See `docs/02-scope-and-release-plan.md`.

## Product Catalog packages

Indicative portfolio packages are documented in `docs/12-portfolio-and-catalog.md`. Prices are for bounded implementations with explicit limits, not unlimited enterprise custom development. Hosting, paid third-party services, large migrations, and scope additions are separately quoted.

## License

No license is included yet. Decide whether this repository will be public, private, open-source, or all-rights-reserved before adding a `LICENSE` file. Do not imply that third-party trademarks or assets belong to this project.
