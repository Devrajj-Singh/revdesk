# 08 — Testing and Quality Strategy

## Test pyramid

### Unit tests

- Lead status transitions and validation.
- Lead conversion decision logic.
- Deal amount/currency validation.
- KPI calculation functions.
- Role/permission predicates.
- AI output parsing and provider error mapping.

### API integration tests

- Authenticated and unauthenticated request behavior.
- Workspace membership validation.
- CRUD behavior and pagination/filtering.
- Lead conversion transaction rollback.
- Stage change + activity/audit atomicity.
- CSV preview/commit and row errors.
- AI endpoint authorization and timeout handling.

### Database/security tests

- RLS with missing workspace context denies access.
- Workspace A cannot access workspace B rows.
- Runtime role is not owner and does not have BYPASSRLS.
- Cross-workspace foreign-key relationships are rejected or blocked at service boundary.
- RLS deny tests assert that rows are unchanged; a zero-row update must not be mistaken for a successful write.

### Frontend tests

- Sign-in, workspace creation, workspace switch, lead creation, lead detail, conversion, deal stage movement, task completion, import preview.
- Keyboard navigation for core forms and menus.
- Empty, loading, validation, unauthorized, not-found, and error states.

### End-to-end demo test

Automate the golden path:

1. Sign in as demo owner.
2. Create or select a seeded workspace.
3. Create a lead.
4. Assign the lead to a sales rep.
5. Convert lead to contact/company/deal.
6. Create a task and activity.
7. Move deal to another stage.
8. Verify the dashboard changes.
9. Request an AI summary and follow-up draft in V1; verify no message is sent.
10. Switch to a second workspace/user and prove the first workspace's data is not visible.

## Quality gates

- Python: Ruff format/lint (`ruff check .`, `ruff format --check .`), strict `mypy src`, and `pytest` (including JWT unit tests, 4x16 RBAC permission matrix tests, lead domain/API tests, auth integration tests, and real PostgreSQL 16 RLS tests in `tests/security/test_postgres_rls.py` when `TEST_DATABASE_ADMIN_URL` is configured — executed automatically against a `postgres:16` service container in GitHub Actions CI).
- TypeScript: ESLint (`pnpm lint`), `tsc --noEmit` (`pnpm typecheck`), Prettier (`pnpm format:check`), `pnpm test` (auth/proxy/env/secret-isolation and lead query/UI tests), and `pnpm build`.
- Browser: Playwright for golden path and critical authorization UI states (M2+).
- Database: `0001_revdesk_schema.sql` through `0004_leads_management.sql` + `runtime-role-template.sql` apply cleanly to an empty disposable PostgreSQL database and run `revdesk_runtime` RLS allow/deny, composite FK, lead isolation, and connection-pool reuse tests.
- Security: secret scan and dependency audit.

## Definition of done

Feature is not done because the happy-path screenshot looks correct. It is done only when permission failures, validation failures, empty states, retry behavior, and data consistency are addressed.
