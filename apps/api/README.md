# API application bootstrap

Use `uv` to create and manage the Python environment:

```bash
cd apps/api
uv init --package
uv add fastapi "uvicorn[standard]" pydantic-settings sqlalchemy asyncpg alembic httpx PyJWT cryptography
uv add --dev pytest pytest-asyncio httpx ruff mypy
```

Add Redis/Celery only when the background-job milestone begins:

```bash
uv add redis celery
```

Suggested source organization:

```text
src/revdesk_api/
├── main.py
├── core/
│   ├── config.py
│   ├── logging.py
│   └── security.py
├── api/v1/
│   ├── router.py
│   └── endpoints/
├── dependencies/
│   ├── auth.py
│   ├── workspace.py
│   └── permissions.py
├── db/
│   ├── session.py
│   └── base.py
├── models/
├── schemas/
├── repositories/
├── services/
│   ├── lead_conversion.py
│   ├── analytics.py
│   └── ai_assistance.py
└── integrations/
    ├── supabase_jwks.py
    └── llm_provider.py

tests/
├── unit/
├── integration/
└── security/
```

Keep route handlers thin. Put business rules in services, persistence in repositories, request/response validation in Pydantic schemas, and permission checks in reusable dependencies/services. Use SQLAlchemy sessions with explicit transaction boundaries. Every tenant-scoped request must establish a validated workspace context inside the same database transaction in which tenant data is queried.
