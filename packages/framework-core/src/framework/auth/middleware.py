"""AuthenticationMiddleware: ASGI middleware that runs the authentication chain.

Design
------
The middleware walks ``AUTHENTICATION_BACKENDS`` in order for every HTTP
request.  The first backend to return a non-``None`` result wins; its user and
auth context are stored in ``request.scope`` for the rest of the request
lifecycle.

Backend instances are created lazily (once, on first HTTP request) and reused
across all subsequent requests.  This is safe because:

- ``BaseAuthentication.authenticate`` is an async coroutine — no shared mutable
  state between calls.
- Instance construction is idempotent (no per-request side-effects at ``__init__``
  time; all work happens in ``authenticate``).

Accessing the authenticated user
---------------------------------
Handlers access authentication state via:

1. ``request.scope.get("user", AnonymousUser())`` — direct scope access.
2. The ``CurrentUser`` dependency (``framework.auth.dependencies``) — preferred
   for ViewSet-less functional handlers.
3. ``self.user`` on a ViewSet instance — populated in ``ViewSet.__init__``.

The middleware sets ``scope["user"]`` and ``scope["auth"]``, not attributes on
the ``Request`` object itself.  This avoids subclassing Starlette's ``Request``
("stitch, don't wrap" principle).
"""

from __future__ import annotations

import importlib
import logging

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from framework.auth.anonymous import AnonymousUser
from framework.auth.base import BaseAuthentication
from framework.exceptions.http import AuthenticationFailed

logger = logging.getLogger(__name__)


def _import_backend(dotted_path: str) -> BaseAuthentication:
    """Import and instantiate an authentication backend from its dotted path."""
    module_path, _, class_name = dotted_path.rpartition(".")
    if not module_path:
        raise ImportError(
            f"AUTHENTICATION_BACKENDS entry '{dotted_path}' must be a dotted "
            "path to a class, e.g. 'myapp.auth.TokenAuthentication'."
        )
    mod = importlib.import_module(module_path)
    cls = getattr(mod, class_name, None)
    if cls is None:
        raise ImportError(
            f"Module '{module_path}' has no attribute '{class_name}'."
        )
    return cls()  # type: ignore[no-any-return]


class AuthenticationMiddleware:
    """ASGI middleware that walks ``AUTHENTICATION_BACKENDS`` in order.

    For each HTTP request:

    1. Each backend's ``authenticate()`` is called in order.
    2. The first backend to return ``(user, auth)`` populates
       ``scope["user"]`` and ``scope["auth"]``.
    3. If a backend raises ``AuthenticationFailed``, a 401 JSON response is
       returned immediately (with a ``WWW-Authenticate`` header if
       ``authenticate_header()`` returns a non-empty string).
    4. If all backends return ``None``, ``scope["user"]`` is set to
       ``AnonymousUser()`` and ``scope["auth"]`` to ``None``.

    Non-HTTP scopes (WebSocket, lifespan) are passed through unchanged.

    Add this middleware by including its dotted path in ``MIDDLEWARE``::

        MIDDLEWARE = [
            "framework.auth.middleware.AuthenticationMiddleware",
        ]

    Configuration (``AUTHENTICATION_BACKENDS`` setting) is read lazily on the
    first request so that settings are guaranteed to be fully loaded by then.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap *app* with authentication logic."""
        self.app = app
        self._backends: list[BaseAuthentication] | None = None

    def _get_backends(self) -> list[BaseAuthentication]:
        """Return backend instances, building them lazily on first call."""
        if self._backends is None:
            from framework.settings import settings

            paths: list[str] = getattr(settings, "AUTHENTICATION_BACKENDS", [])
            self._backends = [_import_backend(p) for p in paths]
            logger.debug(
                "AuthenticationMiddleware: loaded %d backend(s).", len(self._backends)
            )
        return self._backends

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """ASGI entry point."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)

        try:
            for backend in self._get_backends():
                result = await backend.authenticate(request)
                if result is not None:
                    user, auth = result
                    scope["user"] = user
                    scope["auth"] = auth
                    logger.debug(
                        "AuthenticationMiddleware: authenticated via %s.",
                        type(backend).__name__,
                    )
                    break
            else:
                scope["user"] = AnonymousUser()
                scope["auth"] = None

        except AuthenticationFailed as exc:
            # Find the backend that raised to get its WWW-Authenticate header.
            # We walk backends again to find the right one; in practice the
            # failing backend is almost always the one that just ran, so
            # this is O(n) but typically just 1 iteration.
            www_auth: str | None = None
            for backend in self._get_backends():
                header = backend.authenticate_header(request)
                if header:
                    www_auth = header
                    break

            response_body = {
                "error": type(exc).__name__,
                "message": exc.message,
                "details": exc.details,
            }
            headers: dict[str, str] = {}
            if www_auth:
                headers["WWW-Authenticate"] = www_auth
            response = JSONResponse(
                content=response_body,
                status_code=401,
                headers=headers,
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
