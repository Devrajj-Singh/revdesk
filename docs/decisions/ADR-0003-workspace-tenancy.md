# ADR-0003: Shared database, workspace discriminator, and RLS defense in depth

- **Status:** Accepted baseline, subject to security review before real data
- **Decision:** Use one PostgreSQL database with `workspace_id` on every tenant-owned record, validated membership in FastAPI, scoped repository queries, and RLS policies that use transaction-local workspace context.

## Context

A small B2B CRM needs separate business workspaces without the cost and complexity of a database per customer.

## Consequences

- Every tenant-owned query and relationship must include workspace scope.
- RLS is tested for missing context and cross-workspace access.
- FastAPI must validate the user is a member before setting transaction-local tenant context.
- The runtime database role cannot own tables or bypass RLS.
- This is not database-per-tenant isolation and should not be marketed as such.
