"""BasePermission abstract base class with operator composition support."""

from __future__ import annotations

from abc import ABC
from typing import TYPE_CHECKING, Any

from starlette.requests import Request

if TYPE_CHECKING:
    from framework.permissions.composed import AND, NOT, OR


class BasePermission(ABC):  # noqa: B024
    """Base class for all permission checks.

    Subclasses override :meth:`has_permission` and/or
    :meth:`has_object_permission`.  Both read user attributes via ``getattr``
    — no ``isinstance`` checks, no framework User class required.

    Permission classes are **composable** via the bitwise operators::

        perm = IsAuthenticated() & IsAdminUser()   # AND
        perm = IsAuthenticated() | AllowAny()      # OR
        perm = ~IsAuthenticated()                  # NOT

    The composed object is itself a ``BasePermission`` and can be nested
    arbitrarily.

    Class attributes:
        message (str): The error message surfaced in the ``PermissionDenied``
            exception when this permission denies access.  Subclasses should
            override this with a descriptive, user-facing string.
    """

    message: str = "Permission denied."

    async def has_permission(self, request: Request, view: Any) -> bool:
        """Return ``True`` if the request should be permitted.

        Called before the handler body runs.  The default implementation
        always returns ``True`` (allow-all), so subclasses only need to
        override this when they want to restrict access.

        Args:
            request: The current HTTP request.
            view: The ViewSet instance (or ``None`` for functional handlers).
        """
        return True

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        """Return ``True`` if access to *obj* should be permitted.

        Called *after* ``get_object()`` fetches the target instance, but
        *before* the handler body runs on it.  The default implementation
        always returns ``True``.

        Args:
            request: The current HTTP request.
            view: The ViewSet instance.
            obj: The fetched model instance.
        """
        return True

    # ------------------------------------------------------------------
    # Operator overloads for composition
    # ------------------------------------------------------------------

    def __and__(self, other: BasePermission) -> AND:
        from framework.permissions.composed import AND
        return AND(self, other)

    def __or__(self, other: BasePermission) -> OR:
        from framework.permissions.composed import OR
        return OR(self, other)

    def __invert__(self) -> NOT:
        from framework.permissions.composed import NOT
        return NOT(self)
