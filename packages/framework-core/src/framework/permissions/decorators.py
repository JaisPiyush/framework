"""Permission decorators for functional handlers."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from starlette.requests import Request

from framework.exceptions.http import PermissionDenied
from framework.permissions.base import BasePermission

_POK = inspect.Parameter.POSITIONAL_OR_KEYWORD


def require_permissions(
    *permission_classes: type[BasePermission],
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator factory that enforces permission classes before a handler runs.

    Instantiates each class in *permission_classes* and calls
    ``has_permission(request, None)`` before the handler body executes.

    The decorated handler must have (or will have injected) a
    ``request: Request`` parameter so the decorator can run permission checks.
    If the original handler has no ``request`` parameter, one is added to the
    wrapper's ``__signature__`` transparently.

    Raises:
        PermissionDenied: when any permission class denies access.

    Usage::

        @router.get("/admin/stats")
        @require_permissions(IsAdminUser)
        async def admin_stats():
            return {"total": 42}
    """
    def decorator(handler: Callable[..., Any]) -> Callable[..., Any]:
        orig_sig = inspect.signature(handler)
        orig_params = list(orig_sig.parameters.values())

        has_request = any(
            p.annotation is Request or p.name == "request"
            for p in orig_params
        )

        if has_request:
            new_params = orig_params
        else:
            request_param = inspect.Parameter("request", _POK, annotation=Request)
            new_params = [request_param, *orig_params]

        async def _guarded(**kwargs: Any) -> Any:
            req: Request = kwargs["request"]

            for perm_cls in permission_classes:
                perm = perm_cls()
                if not await perm.has_permission(req, None):
                    raise PermissionDenied(perm.message)

            if has_request:
                call_kwargs = kwargs
            else:
                call_kwargs = {k: v for k, v in kwargs.items() if k != "request"}

            result = handler(**call_kwargs)
            if inspect.isawaitable(result):
                return await result
            return result

        _guarded.__name__ = getattr(handler, "__name__", "guarded_handler")
        _guarded.__qualname__ = getattr(handler, "__qualname__", "guarded_handler")
        _guarded.__annotations__ = {}
        _guarded.__signature__ = inspect.Signature(new_params)  # type: ignore[attr-defined]
        return _guarded

    return decorator
