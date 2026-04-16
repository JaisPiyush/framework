"""Optional Protocol mixins for type-safe user attribute access.

These Protocols are **not** used by the framework itself — built-in permissions
always use ``getattr`` at runtime to remain independent of any specific user type.

These are provided as a static-analysis aid for application code.  If your User
model declares ``is_authenticated: bool`` as a typed attribute, you can use
``cast(HasIsAuthenticated, request.scope["user"]).is_authenticated`` and your
type checker will understand the attribute access.

Usage (mypy / pyright)::

    from framework.permissions.protocols import HasIsAuthenticated
    from typing import cast

    user = cast(HasIsAuthenticated, request.scope.get("user"))
    if user.is_authenticated:
        ...

Runtime ``isinstance`` checks also work because these are
``@runtime_checkable`` Protocols::

    if isinstance(user, HasIsAuthenticated):
        print(user.is_authenticated)

None of these Protocols are required — you may use them selectively where
type safety matters to you.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HasIsAuthenticated(Protocol):
    """Protocol for user objects that expose ``is_authenticated``."""

    is_authenticated: bool


@runtime_checkable
class HasIsAdmin(Protocol):
    """Protocol for user objects that expose ``is_admin``."""

    is_admin: bool


@runtime_checkable
class HasIsStaff(Protocol):
    """Protocol for user objects that expose ``is_staff``."""

    is_staff: bool


@runtime_checkable
class HasIsActive(Protocol):
    """Protocol for user objects that expose ``is_active``."""

    is_active: bool


@runtime_checkable
class HasId(Protocol):
    """Protocol for user objects that expose an ``id`` attribute."""

    id: object
