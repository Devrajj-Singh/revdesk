"""Async SQLAlchemy engine, session factory, and transaction-local tenant context."""

from collections.abc import AsyncIterator
from functools import lru_cache
from uuid import UUID

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from revdesk_api.core.config import Settings, get_settings
from revdesk_api.core.exceptions import AppError


@lru_cache(maxsize=4)
def get_async_engine(
    *,
    database_url: str,
    pool_size: int = 5,
    max_overflow: int = 10,
) -> AsyncEngine:
    """Create and cache an async SQLAlchemy engine for PostgreSQL."""
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
    )


def get_session_factory(settings: Settings) -> async_sessionmaker[AsyncSession]:
    """Return an async_sessionmaker bound to the configured database engine."""
    if settings.database_url is None:
        raise AppError(
            code="database_unavailable",
            message="Database connection is not configured",
            status_code=503,
        )

    engine = get_async_engine(
        database_url=settings.database_url.get_secret_value(),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
    )
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


async def get_db_session(
    settings: Settings = Depends(get_settings),
) -> AsyncIterator[AsyncSession]:
    """Yield an AsyncSession for a single request lifecycle."""
    factory = get_session_factory(settings)
    async with factory() as session:
        yield session


async def set_transaction_context(
    session: AsyncSession,
    *,
    user_id: UUID,
    workspace_id: UUID | None = None,
) -> None:
    """Set transaction-local PostgreSQL GUC context for RLS policies.

    Uses ``set_config(..., true)`` so context is strictly transaction-local
    and cannot leak across pooled connections after commit or rollback.
    """
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
    await session.execute(
        text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
        {"workspace_id": str(workspace_id) if workspace_id is not None else ""},
    )


async def clear_transaction_context(session: AsyncSession) -> None:
    """Explicitly clear transaction-local tenant context GUCs."""
    await session.execute(text("SELECT set_config('app.user_id', '', true)"))
    await session.execute(text("SELECT set_config('app.workspace_id', '', true)"))
