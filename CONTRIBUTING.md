# Contributing to RevDesk

## Working agreements

- Create an issue before substantial work.
- Work in a short-lived branch: `feat/<issue>-short-name`, `fix/<issue>-short-name`, `docs/<issue>-short-name`.
- Keep pull requests focused and link the relevant issue.
- Do not commit secrets, real customer data, access tokens, `.env` files, database dumps, or unlicensed assets.
- Schema changes require a migration and updated data-model documentation.
- Authorization changes require positive and negative tests, including cross-tenant denial tests.

## Commit convention

Use Conventional Commit-style messages:

- `feat: add lead assignment`
- `fix: prevent cross-workspace deal lookup`
- `docs: clarify lead conversion flow`
- `test: cover manager role permissions`
- `refactor: isolate AI provider adapter`

## Definition of done

A change is complete only when:

1. Acceptance criteria are satisfied.
2. Relevant unit, integration, or end-to-end tests pass.
3. Authorization and validation are enforced server-side.
4. Errors, loading states, and empty states are handled.
5. API/schema documentation is updated where needed.
6. No secrets or real customer information are included.
7. The pull request describes test evidence and any known limitation.

## Pull-request checklist

See `.github/PULL_REQUEST_TEMPLATE.md`.
