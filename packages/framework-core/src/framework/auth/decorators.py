"""Authentication decorators for functional handlers."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from starlette.requests import Request

from framework.auth.anonymous import AnonymousUser
from framework.exceptions.http import NotAuthenticated

_POK = inspect.Parameter.POSITIONAL_OR_KEYWORD


def authentication_required(handler: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator that enforces authentication before the handler runs.

    Checks the resolved user in two ways (whichever is available):

    1. A ``user`` keyword argument already resolved by the DI system (e.g. a
       ``CurrentUser`` parameter) — checked directly.
    2. A ``request`` keyword argument — reads ``scope["user"]``.

    If neither is present, falls back to ``AnonymousUser``.

    The decorated handler's ``__signature__`` is preserved so the resolver
    classifies its parameters normally.  If the handler has no ``request``
    parameter, one is injected into the signature so the decorator can read
    the scope for the auth check.

    Raises:
        NotAuthenticated: if ``getattr(user, "is_authenticated", False)``
            is falsy.

    Usage::

        @router.get("/me")
        @authentication_required
        async def me(user: CurrentUser):
            return {"username": user.username}
    """
    orig_sig = inspect.signature(handler)
    orig_params = list(orig_sig.parameters.values())

    has_request = any(
        p.annotation is Request or p.name == "request"
        for p in orig_params
    )
    has_user_param = "user" in orig_sig.parameters

    if has_request:
        new_params = orig_params
    else:
        request_param = inspect.Parameter("request", _POK, annotation=Request)
        new_params = [request_param, *orig_params]

    async def _checked(**kwargs: Any) -> Any:
        # Prefer already-resolved user kwarg over scope lookup.
        if has_user_param:
            user: Any = kwargs.get("user", AnonymousUser())
        else:
            req: Request | None = kwargs.get("request")
            user = (
                req.scope.get("user", AnonymousUser()) if req is not None
                else AnonymousUser()
            )

        if not getattr(user, "is_authenticated", False):
            raise NotAuthenticated("Authentication required.")

        # Call the original handler, stripping the injected request param
        # if it was not part of the original signature.
        call_kwargs = kwargs if has_request else {k: v for k, v in kwargs.items() if k != "request"}

        result = handler(**call_kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    _checked.__name__ = getattr(handler, "__name__", "authenticated_handler")
    _checked.__qualname__ = getattr(handler, "__qualname__", "authenticated_handler")
    _checked.__annotations__ = {}
    _checked.__signature__ = inspect.Signature(new_params)  # type: ignore[attr-defined]
    return _checked
