"""Reusable FastAPI RBAC permission dependencies."""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Depends

from revdesk_api.core.permissions import Permission, require_permission
from revdesk_api.dependencies.workspace import WorkspaceContext, get_workspace_context


def require_workspace_permission(
    permission: Permission,
) -> Callable[[WorkspaceContext], Coroutine[Any, Any, WorkspaceContext]]:
    """Dependency factory requiring ``permission`` in the active workspace."""

    async def _dependency(
        context: WorkspaceContext = Depends(get_workspace_context),
    ) -> WorkspaceContext:
        require_permission(context.role, permission)
        return context

    return _dependency
