"""Composed permission classes: AND, OR, NOT combinators.

All three are subclasses of ``BasePermission`` and are themselves composable,
so ``(IsAuthenticated() & IsAdminUser()) | AllowAny()`` works as expected.

Evaluation is short-circuit:
- ``AND`` evaluates the second operand only if the first returns ``True``.
- ``OR`` evaluates the second operand only if the first returns ``False``.
- ``NOT`` inverts a single permission's result.
"""

from __future__ import annotations

from typing import Any

from starlette.requests import Request

from framework.permissions.base import BasePermission


class AND(BasePermission):
    """Permission that passes only when *both* operands pass.

    Short-circuits: if *a* denies, *b* is not evaluated.
    ``message`` comes from whichever operand failed.
    """

    def __init__(self, a: BasePermission, b: BasePermission) -> None:
        self.a = a
        self.b = b
        self.message = a.message  # default; updated dynamically below

    async def has_permission(self, request: Request, view: Any) -> bool:
        if not await self.a.has_permission(request, view):
            self.message = self.a.message
            return False
        if not await self.b.has_permission(request, view):
            self.message = self.b.message
            return False
        return True

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        if not await self.a.has_object_permission(request, view, obj):
            self.message = self.a.message
            return False
        if not await self.b.has_object_permission(request, view, obj):
            self.message = self.b.message
            return False
        return True


class OR(BasePermission):
    """Permission that passes when *either* operand passes.

    Short-circuits: if *a* allows, *b* is not evaluated.
    ``message`` comes from *b* (the last-evaluated denial) when both fail.
    """

    def __init__(self, a: BasePermission, b: BasePermission) -> None:
        self.a = a
        self.b = b
        self.message = b.message

    async def has_permission(self, request: Request, view: Any) -> bool:
        if await self.a.has_permission(request, view):
            return True
        if not await self.b.has_permission(request, view):
            self.message = self.b.message
            return False
        return True

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        if await self.a.has_object_permission(request, view, obj):
            return True
        if not await self.b.has_object_permission(request, view, obj):
            self.message = self.b.message
            return False
        return True


class NOT(BasePermission):
    """Permission that inverts another permission's result.

    The ``message`` is taken from the wrapped permission and prefixed with
    "Not allowed: " to make denial reasons clear.
    """

    def __init__(self, perm: BasePermission) -> None:
        self.perm = perm
        self.message = f"Not allowed: {perm.message}"

    async def has_permission(self, request: Request, view: Any) -> bool:
        return not await self.perm.has_permission(request, view)

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        return not await self.perm.has_object_permission(request, view, obj)
