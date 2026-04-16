"""BaseAuthentication abstract base class.

The framework provides the *contract* (this ABC) and nothing else.  No
concrete authentication backends ship with the framework.  Users implement
their own by subclassing ``BaseAuthentication``.

Why no built-ins?
-----------------
Every backend requires application-specific knowledge:

- **Token auth** needs to know where tokens are stored (DB, Redis, in-memory).
- **JWT auth** needs the signing key, algorithm, and expiry policy — all
  user-configured.
- **Session auth** needs the session backend and cookie settings.
- **Basic auth** needs the password hash algorithm the application chose.

Shipping a ``TokenAuthentication`` or ``JWTAuthentication`` that works for all
these configurations is impossible without importing user models, which the
framework explicitly does not do (see Phase 4 guiding principles).

Worked example (copy-paste starting point)
------------------------------------------
The ``examples/auth_demo/apps/accounts/auth.py`` module shows a complete
``TokenAuthentication`` backend that:

1. Reads the ``Authorization: Bearer <key>`` header.
2. Returns ``None`` if the header is absent or malformed (not our responsibility).
3. Looks up the token in the application's ``Token`` model.
4. Raises ``AuthenticationFailed`` for invalid or inactive credentials.
5. Returns ``(user, token)`` on success.

Copy that file and adapt it to your application's models and token format.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from starlette.requests import Request


class BaseAuthentication(ABC):
    """Abstract base for authentication backends.

    Subclasses authenticate a request and return ``(user, auth)`` on success,
    or ``None`` to indicate "this backend does not recognise this request —
    try the next one."

    The framework makes **no assumptions** about the ``user`` type.  Permission
    classes check user attributes via ``getattr``, so any object that exposes
    ``is_authenticated``, ``is_admin``, or other relevant attributes works
    without subclassing a framework base class.

    Usage::

        class TokenAuthentication(BaseAuthentication):
            async def authenticate(self, request: Request):
                header = request.headers.get("authorization", "")
                if not header.startswith("Bearer "):
                    return None                       # not our request
                key = header.removeprefix("Bearer ").strip()
                token = await Token.filter(key=key).select_related("user").first()
                if token is None:
                    raise AuthenticationFailed("Invalid token.")
                return token.user, token

            def authenticate_header(self, request: Request) -> str:
                return 'Bearer realm="api"'
    """

    @abstractmethod
    async def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        """Attempt to authenticate *request*.

        Returns:
            ``(user, auth_context)`` tuple on success.  ``user`` is whatever
            object the application uses to represent the authenticated
            principal.  ``auth_context`` is any supplementary data (e.g. the
            token object, scopes list) that may be useful to handlers.

            ``None`` to signal that this backend does not recognise the
            request.  The middleware will try the next backend in the chain.

        Raises:
            AuthenticationFailed: To short-circuit the chain with an
                immediate 401 response.  Use this when credentials *were*
                supplied but are invalid (wrong token, expired session, etc.)
                — as opposed to absent credentials, for which you should
                return ``None``.
        """
        ...

    def authenticate_header(self, request: Request) -> str | None:
        """Return the value for the ``WWW-Authenticate`` response header.

        Called when this backend raises ``AuthenticationFailed``.  The
        returned string (if any) is sent as ``WWW-Authenticate: <value>`` in
        the 401 response.

        The default returns ``None`` (no ``WWW-Authenticate`` header).

        Override to provide realm/scheme information, e.g.::

            def authenticate_header(self, request: Request) -> str:
                return 'Bearer realm="api"'
        """
        return None
