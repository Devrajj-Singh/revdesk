# ADR-0002: Supabase Auth and PostgreSQL as managed identity/data foundation

- **Status:** Accepted baseline
- **Decision:** Use Supabase Auth for identity and Supabase-managed PostgreSQL for data; FastAPI owns business APIs through SQLAlchemy.

## Context

The product needs reliable user sessions, email verification, password recovery, and a relational database. Building password management from scratch would add risk without differentiating the portfolio product.

## Consequences

- Supabase Auth manages identities and JWT issuance.
- FastAPI verifies JWTs and separately checks workspace membership/permissions.
- Use a dedicated least-privilege database runtime role; migrations use a privileged connection.
- Do not mix direct browser Data API access and backend-owned data access without explicit policy design.
