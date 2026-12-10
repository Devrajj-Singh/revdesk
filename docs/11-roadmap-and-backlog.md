# 11 — Roadmap and GitHub Backlog

Build sequentially. Do not parallelize feature work before identity and tenant isolation are stable.

The repository currently tracks implementation in GitHub Issues. Each task is tagged with its phase label (\`milestone:M0\` through \`milestone:M7\`), along with type, priority, area and size labels. The [TRACKER] issues below act as phase-level checklists and define exit criteria.

> Note: The connected GitHub integration used to prepare this repository can create issues and apply labels, but cannot create native GitHub Milestones or Projects boards. The phase tracker issues and labels are the current tracking mechanism.

## M0 — Repository & Engineering Foundation

**Tracker:** [#32 — M0](https://github.com/Devrajj-Singh/revdesk/issues/32)  
**Task issues:** [#1](https://github.com/Devrajj-Singh/revdesk/issues/1) · [#2](https://github.com/Devrajj-Singh/revdesk/issues/2) · [#3](https://github.com/Devrajj-Singh/revdesk/issues/3) · [#4](https://github.com/Devrajj-Singh/revdesk/issues/4)

- [ ] Bootstrap the Next.js App Router app with TypeScript strict mode.
- [ ] Bootstrap the FastAPI app and health endpoints.
- [ ] Establish local development, environment validation, formatting, linting, type-checking and tests.
- [ ] Enable CI after app manifests and lockfiles are committed.

**Exit:** clean local setup; web and API boot; quality checks and CI run.

## M1 — Identity, Workspaces & Tenant Security

**Tracker:** [#33 — M1](https://github.com/Devrajj-Singh/revdesk/issues/33)  
**Task issues:** [#5](https://github.com/Devrajj-Singh/revdesk/issues/5) · [#6](https://github.com/Devrajj-Singh/revdesk/issues/6) · [#7](https://github.com/Devrajj-Singh/revdesk/issues/7) · [#8](https://github.com/Devrajj-Singh/revdesk/issues/8) · [#9](https://github.com/Devrajj-Singh/revdesk/issues/9) · [#10](https://github.com/Devrajj-Singh/revdesk/issues/10)

- [ ] Configure Supabase Auth and session handling.
- [ ] Verify access tokens in FastAPI using trusted signing configuration.
- [ ] Implement profiles, workspaces, memberships and invitations.
- [ ] Implement owner/admin/manager/sales_rep permissions.
- [ ] Apply tenant RLS and least-privilege runtime DB access.
- [ ] Add cross-workspace allow/deny tests.

**Exit:** two workspaces with separate users; cross-tenant access is denied by API and database tests.

## M2 — Core CRM Records & Pipeline

**Tracker:** [#34 — M2](https://github.com/Devrajj-Singh/revdesk/issues/34)  
**Task issues:** [#11](https://github.com/Devrajj-Singh/revdesk/issues/11) · [#12](https://github.com/Devrajj-Singh/revdesk/issues/12) · [#13](https://github.com/Devrajj-Singh/revdesk/issues/13) · [#14](https://github.com/Devrajj-Singh/revdesk/issues/14)

- [ ] Implement lead CRUD, search, filtering and assignment.
- [ ] Implement companies and contacts.
- [ ] Implement pipeline stages and deals with Kanban/list views.
- [ ] Implement atomic lead conversion.

**Exit:** lead-to-contact/company/deal workflow works end-to-end.

## M3 — Sales Activities, Tasks & CSV

**Tracker:** [#35 — M3](https://github.com/Devrajj-Singh/revdesk/issues/35)  
**Task issues:** [#15](https://github.com/Devrajj-Singh/revdesk/issues/15) · [#16](https://github.com/Devrajj-Singh/revdesk/issues/16) · [#17](https://github.com/Devrajj-Singh/revdesk/issues/17) · [#18](https://github.com/Devrajj-Singh/revdesk/issues/18) · [#19](https://github.com/Devrajj-Singh/revdesk/issues/19)

- [ ] Implement activity timeline and notes.
- [ ] Implement tasks, assignments and follow-up reminders.
- [ ] Implement CSV lead import preview, mapping and row validation.
- [ ] Implement safe CSV export with formula-injection protection.
- [ ] Add append-only audit trail for critical actions.

**Exit:** a representative can manage a normal day of sales work in RevDesk.

## M4 — Analytics & Product Polish

**Tracker:** [#36 — M4](https://github.com/Devrajj-Singh/revdesk/issues/36)  
**Task issues:** [#20](https://github.com/Devrajj-Singh/revdesk/issues/20) · [#21](https://github.com/Devrajj-Singh/revdesk/issues/21) · [#22](https://github.com/Devrajj-Singh/revdesk/issues/22)

- [ ] Implement dashboard aggregation endpoints and date filters.
- [ ] Add deterministic fictional demo data and reset workflow.
- [ ] Complete loading/empty/error states, responsive UI and accessibility checks.
- [ ] Verify dashboard metrics against seeded records.

**Exit:** metrics reconcile to database fixtures and the demo is stable.

## M5 — Human-Reviewed AI Assistance

**Tracker:** [#37 — M5](https://github.com/Devrajj-Singh/revdesk/issues/37)  
**Task issues:** [#23](https://github.com/Devrajj-Singh/revdesk/issues/23) · [#24](https://github.com/Devrajj-Singh/revdesk/issues/24) · [#25](https://github.com/Devrajj-Singh/revdesk/issues/25)

- [ ] Implement a provider adapter and typed response schemas.
- [ ] Implement lead summaries and follow-up drafts.
- [ ] Minimize and permission-check CRM context.
- [ ] Add rate/token budgets, safe failure handling and an evaluation set.
- [ ] Keep all external communication under human approval.

**Exit:** AI suggestions are useful and traceable; AI cannot autonomously send messages or mutate CRM data.

## M6 — API Integrations & Background Processing

**Tracker:** [#38 — M6](https://github.com/Devrajj-Singh/revdesk/issues/38)  
**Task issues:** [#26](https://github.com/Devrajj-Singh/revdesk/issues/26) · [#27](https://github.com/Devrajj-Singh/revdesk/issues/27) · [#28](https://github.com/Devrajj-Singh/revdesk/issues/28)

- [ ] Implement scoped API key creation/revocation with hashed secrets.
- [ ] Implement public lead intake and rate limiting.
- [ ] Implement signed webhooks, retries and delivery history.
- [ ] Add a durable worker for imports and webhook delivery.

**Exit:** lead intake and webhook delivery are demonstrated with a local test receiver.

## M7 — Deployment, Security Review & Portfolio Release

**Tracker:** [#39 — M7](https://github.com/Devrajj-Singh/revdesk/issues/39)  
**Task issues:** [#29](https://github.com/Devrajj-Singh/revdesk/issues/29) · [#30](https://github.com/Devrajj-Singh/revdesk/issues/30) · [#31](https://github.com/Devrajj-Singh/revdesk/issues/31)

- [ ] Deploy web/API and configure demo environments.
- [ ] Verify backup/restore and release procedures.
- [ ] Complete security checklist and E2E golden path.
- [ ] Produce screenshots, architecture diagrams, README walkthrough and demo video.
- [ ] Publish a truthful portfolio case study with demo-data disclosure.
- [ ] Prepare Project Catalog packages with bounded deliverables.

**Exit:** reproducible, deployed and documented demo suitable for client review.

## GitHub label conventions

- **Phase:** \`milestone:M0\` through \`milestone:M7\`.
- **Type:** \`type:feature\`, \`type:chore\`, \`type:docs\`, \`type:testing\` (additional types can be added when needed).
- **Priority:** \`priority:P0\` (critical), \`priority:P1\` (high), \`priority:P2\` (normal).
- **Area:** \`area:web\`, \`area:api\`, \`area:database\`, \`area:auth\`, \`area:ai\`, \`area:integrations\`, \`area:devops\`, \`area:security\`, \`area:testing\`, \`area:documentation\`.
- **Size:** \`size:S\`, \`size:M\`, \`size:L\`, \`size:XL\`.

## Working rules

1. Start with M0 and work in milestone order. Do not skip tenant security to build UI features.
2. Every implementation issue must satisfy its acceptance criteria before closing.
3. Use a branch named \`feat/<issue-number>-short-name\`, \`fix/<issue-number>-short-name\`, or \`docs/<issue-number>-short-name\`.
4. Reference the issue in the pull request and include tests/evidence.
5. Never commit secrets, real customer data, access tokens, \`.env\` files or database dumps.
6. Keep the MVP scope narrow; move non-essential features to the later roadmap rather than expanding a milestone.
