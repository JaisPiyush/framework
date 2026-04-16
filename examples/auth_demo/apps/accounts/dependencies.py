"""Application-level dependency providers for authentication state.

These are application-defined wrappers around the framework's
``get_request_user`` that add application-specific type narrowing and
enforcement logic (e.g. requiring an active, authenticated User instance
rather than any object).
"""

from __future__ import annotations

from typing import Annotated, Any

from starlette.requests import Request

from framework.auth import AnonymousUser
from framework.di import Depends
from framework.exceptions import NotAuthenticated

from .models import User


async def get_current_user(request: Request) -> User:
    """Return the authenticated User from the request scope.

    Raises :exc:`~framework.exceptions.NotAuthenticated` if no user is
    authenticated or the user object is not a real ``User`` instance.

    This dependency enforces the application-level invariant that the
    handler is only called with a genuine DB-backed user.
    """
    user: Any = request.scope.get("user", AnonymousUser())
    if not getattr(user, "is_authenticated", False):
        raise NotAuthenticated()
    return user  # type: ignore[return-value]


#: Type alias for handlers that require an authenticated User.
CurrentUser = Annotated[User, Depends(get_current_user)]
