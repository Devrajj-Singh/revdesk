# 11 — Roadmap and GitHub Backlog

Build sequentially. Do not parallelize features before the foundation and tenancy rules are stable.

## Milestone M0 — Repository and engineering foundation

- [ ] Create GitHub repository and add this starter pack.
- [ ] Create `web` app with Next.js App Router and TypeScript strict mode.
- [ ] Create FastAPI app and health endpoints.
- [ ] Add formatting/lint/type/test scripts.
- [ ] Add CI workflow after app lockfiles exist.
- [ ] Add issue templates, PR template, branch rules, and project board.

**Exit:** clean local setup; web and API boot; CI checks run.

## Milestone M1 — Identity, workspace, and tenant security

- [ ] Configure Supabase Auth and cookie-aware Next.js clients.
- [ ] Implement JWT verification in FastAPI using trusted Supabase signing configuration.
- [ ] Implement profiles, workspaces, memberships, invitations.
- [ ] Implement owner/admin/manager/sales-rep permissions.
- [ ] Apply tenant RLS and least-privilege runtime DB role.
- [ ] Add RLS and cross-workspace tests.
- [ ] Build workspace onboarding and switcher.

**Exit:** two workspaces with separate users; cross-tenant access denied by tests and API.

## Milestone M2 — Core CRM records

- [ ] Leads CRUD, filtering, search, assignment.
- [ ] Companies CRUD.
- [ ] Contacts CRUD and company relationship.
- [ ] Pipeline stages and deals CRUD.
- [ ] Deal Kanban/list view and stage transitions.
- [ ] Lead conversion service and transaction tests.

**Exit:** lead-to-contact/company/deal flow works end to end.

## Milestone M3 — Daily operations

- [ ] Activities and notes timeline.
- [ ] Tasks, assignment, due dates, completion.
- [ ] CSV lead import preview/commit and error results.
- [ ] CSV export with formula-injection protection.
- [ ] Audit trail for critical actions.

**Exit:** a rep can run a day of sales work in the product.

## Milestone M4 — Analytics and product polish

- [ ] Dashboard aggregation endpoints.
- [ ] Date filters and metric definitions.
- [ ] Seed/demo dataset and reset script.
- [ ] Empty/loading/error/accessibility states.
- [ ] Performance test with seeded dataset.

**Exit:** dashboard numbers reconcile to database fixtures and the demo is stable.

## Milestone M5 — AI assistance

- [ ] Provider adapter and typed response schema.
- [ ] Lead summary generation.
- [ ] Follow-up draft generation.
- [ ] Prompt/context minimization and redaction.
- [ ] AI rate/token budgets and failure handling.
- [ ] Evaluation set for factuality, relevance, and unsupported claims.
- [ ] Human edit/copy/discard flow.

**Exit:** AI features are useful, traceable, and cannot trigger autonomous external actions.

## Milestone M6 — Integrations and background processing

- [ ] Scoped API key creation/revocation (hash stored, secret shown once).
- [ ] Public lead intake endpoint and rate limiting.
- [ ] Webhook endpoint configuration and signing.
- [ ] Durable delivery queue with retries and delivery history.
- [ ] Async CSV import if larger uploads are supported.
- [ ] Integration documentation and sample webhook receiver.

**Exit:** lead intake and webhook delivery are demonstrated using a local test receiver.

## Milestone M7 — Release and portfolio

- [ ] Deploy web/API and configure staging/demo environments.
- [ ] Verify backups/restore and release procedure.
- [ ] Complete security checklist and E2E golden path.
- [ ] Produce screenshots, architecture diagrams, README walkthrough, and short demo video.
- [ ] Publish portfolio case study with honest scope and demo-data disclosure.
- [ ] Create Project Catalog packages with bounded deliverables.

**Exit:** reproducible, deployed, documented demo suitable for client review.

## GitHub labels

- Type: `type:feature`, `type:bug`, `type:docs`, `type:refactor`, `type:security`, `type:testing`, `type:chore`.
- Priority: `priority:P0`, `priority:P1`, `priority:P2`, `priority:P3`.
- Area: `area:web`, `area:api`, `area:database`, `area:auth`, `area:ai`, `area:integrations`, `area:devops`.
- Size: `size:XS`, `size:S`, `size:M`, `size:L`, `size:XL`.

## Starter issues to create

1. Bootstrap Next.js App Router app.
2. Bootstrap FastAPI app and health endpoints.
3. Configure local development and environment validation.
4. Add Supabase Auth integration.
5. Create workspace and membership migrations.
6. Implement JWT verification and active workspace dependency.
7. Add RLS policies and cross-tenant security tests.
8. Implement lead CRUD and list filters.
9. Implement contacts and companies.
10. Implement pipeline stages and deal CRUD.
11. Implement atomic lead conversion.
12. Implement activity timeline and tasks.
13. Implement CSV lead import/export.
14. Implement dashboard metrics.
15. Implement AI lead summary and follow-up draft.
16. Implement public lead intake API and webhooks.
17. Deploy and produce portfolio evidence.
