"""Depends-based providers for authentication state.

These are the canonical way to inject the authenticated user into functional
handlers.  ViewSets use ``self.user`` instead, which is populated from the
same scope keys.

Usage::

    from framework.auth.dependencies import CurrentUser, CurrentAuth

    @router.get("/me")
    async def me(user: CurrentUser) -> dict:
        return {"username": user.username}

The ``CurrentUser`` type alias resolves to ``Annotated[Any, Depends(get_request_user)]``,
so the resolver treats it like any other ``Depends`` parameter.

Note: these providers work only when ``AuthenticationMiddleware`` (or equivalent
middleware that sets ``scope["user"]``) is active.  Without middleware, every
request returns ``AnonymousUser``.
"""

from __future__ import annotations

from typing import Annotated, Any

from starlette.requests import Request

from framework.auth.anonymous import AnonymousUser
from framework.di.depends import Depends


async def get_request_user(request: Request) -> Any:
    """Return the authenticated user from the request scope.

    Falls back to a fresh ``AnonymousUser`` if the scope key is absent
    (i.e. ``AuthenticationMiddleware`` is not in the middleware stack).
    """
    return request.scope.get("user", AnonymousUser())


async def get_request_auth(request: Request) -> Any:
    """Return the authentication context (e.g. token object) from the scope.

    Returns ``None`` if no backend authenticated the request.
    """
    return request.scope.get("auth")


#: Annotated alias for the current authenticated user.
#: Resolves to the object set by ``AuthenticationMiddleware`` in
#: ``scope["user"]``, or ``AnonymousUser()`` if middleware is absent.
CurrentUser = Annotated[Any, Depends(get_request_user)]

#: Annotated alias for the current authentication context.
#: Resolves to the object set by ``AuthenticationMiddleware`` in
#: ``scope["auth"]``, or ``None`` if no backend authenticated the request.
CurrentAuth = Annotated[Any, Depends(get_request_auth)]
