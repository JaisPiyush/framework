"""Built-in permission classes.

All built-ins use ``getattr`` for user attribute access — no ``isinstance``
checks, no framework User class imported.  Any user object that exposes the
relevant boolean attributes works with these permissions out of the box.

Users whose models don't use these exact attribute names should write their
own permission subclasses (they are trivial one-method overrides).
"""

from __future__ import annotations

from typing import Any

from starlette.requests import Request

from framework.permissions.base import BasePermission

#: HTTP methods that are considered "safe" (read-only).
SAFE_METHODS: tuple[str, ...] = ("GET", "HEAD", "OPTIONS")


class AllowAny(BasePermission):
    """Always allows access.

    Useful as a no-op permission for public endpoints, or as the base in
    compositions like ``IsAuthenticated() | AllowAny()``.
    """

    async def has_permission(self, request: Request, view: Any) -> bool:
        return True

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        return True


class IsAuthenticated(BasePermission):
    """Allows access only to authenticated users.

    Checks ``getattr(user, "is_authenticated", False)``.  Any user object
    that exposes a truthy ``is_authenticated`` attribute passes.

    Works with the framework's ``AnonymousUser`` (which has
    ``is_authenticated = False``) and with any application User model that
    exposes ``is_authenticated`` as a property or class attribute.
    """

    message = "Authentication required."

    async def has_permission(self, request: Request, view: Any) -> bool:
        user = request.scope.get("user")
        return bool(getattr(user, "is_authenticated", False))


class IsAdminUser(BasePermission):
    """Allows access only to admin/staff users.

    Checks ``getattr(user, "is_admin", False) or getattr(user, "is_staff", False)``.
    Both attributes are checked because different applications use different
    naming conventions.
    """

    message = "Administrator privileges required."

    async def has_permission(self, request: Request, view: Any) -> bool:
        user = request.scope.get("user")
        return bool(
            getattr(user, "is_admin", False)
            or getattr(user, "is_staff", False)
        )


class IsAuthenticatedOrReadOnly(BasePermission):
    """Full access for authenticated users; read-only access for anonymous users.

    Safe methods (GET, HEAD, OPTIONS) are allowed for everyone.
    All other methods require authentication.
    """

    message = "Authentication required for write operations."

    async def has_permission(self, request: Request, view: Any) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.scope.get("user")
        return bool(getattr(user, "is_authenticated", False))
