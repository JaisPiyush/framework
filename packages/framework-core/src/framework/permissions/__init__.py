"""framework.permissions — permission classes and composition.

Built-in classes
----------------
- :class:`AllowAny`                  — always allows.
- :class:`IsAuthenticated`           — requires ``user.is_authenticated``.
- :class:`IsAdminUser`               — requires ``user.is_admin`` or ``user.is_staff``.
- :class:`IsAuthenticatedOrReadOnly` — safe methods open; write methods require auth.

All built-ins use ``getattr`` for user attribute access.  No framework User
class is imported or required.

Composition
-----------
``BasePermission`` supports ``&``, ``|``, and ``~`` operators::

    perm = IsAuthenticated() & IsAdminUser()
    perm = IsAuthenticated() | AllowAny()
    perm = ~IsAuthenticated()

Optional type-safety protocols are in :mod:`framework.permissions.protocols`.

Functional-handler decorator
-----------------------------
:func:`require_permissions` wraps a functional handler with permission checks::

    @router.get("/admin")
    @require_permissions(IsAdminUser)
    async def admin_view():
        ...
"""

from framework.permissions.base import BasePermission
from framework.permissions.builtins import (
    SAFE_METHODS,
    AllowAny,
    IsAdminUser,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from framework.permissions.composed import AND, NOT, OR
from framework.permissions.decorators import require_permissions

__all__ = [
    "AND",
    "NOT",
    "OR",
    "SAFE_METHODS",
    "AllowAny",
    "BasePermission",
    "IsAdminUser",
    "IsAuthenticated",
    "IsAuthenticatedOrReadOnly",
    "require_permissions",
]
