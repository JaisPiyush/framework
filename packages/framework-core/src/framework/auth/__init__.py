"""framework.auth — authentication contract and middleware.

The framework ships:

- :class:`BaseAuthentication` — ABC that all backends must subclass.
- :class:`AnonymousUser`      — default user when no backend authenticates.
- :class:`AuthenticationMiddleware` — ASGI middleware that runs the chain.
- :exc:`AuthenticationFailed` — raise inside a backend to short-circuit with 401.
- :func:`authentication_required` — decorator for functional handlers.
- :data:`CurrentUser` / :data:`CurrentAuth` — ``Depends``-based type aliases.

The framework does **not** ship any concrete authentication backends
(no ``TokenAuthentication``, no ``JWTAuthentication``, no ``SessionAuthentication``).
See ``examples/auth_demo/apps/accounts/auth.py`` for a complete starting template.
"""

from framework.auth.anonymous import AnonymousUser
from framework.auth.base import BaseAuthentication
from framework.auth.decorators import authentication_required
from framework.auth.dependencies import CurrentAuth, CurrentUser
from framework.auth.middleware import AuthenticationMiddleware
from framework.exceptions.http import AuthenticationFailed

__all__ = [
    "AnonymousUser",
    "AuthenticationFailed",
    "AuthenticationMiddleware",
    "BaseAuthentication",
    "CurrentAuth",
    "CurrentUser",
    "authentication_required",
]
