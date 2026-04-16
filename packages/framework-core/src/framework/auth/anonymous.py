"""AnonymousUser: the default request user when no backend authenticates."""

from __future__ import annotations


class AnonymousUser:
    """Default value of ``request.scope['user']`` when no backend authenticates.

    Exposes the duck-typed attributes that built-in permission classes check via
    ``getattr``.  All attributes are ``False``/``None`` — the user is completely
    unauthenticated and unprivileged.

    This class may be subclassed or replaced entirely.  The framework only ever
    instantiates it in :class:`~framework.auth.middleware.AuthenticationMiddleware`
    as the fallback when every backend returns ``None``.  Applications that want a
    richer anonymous user can register a backend that always returns a custom
    anonymous object.

    Attributes:
        is_authenticated: Always ``False``.
        is_admin:         Always ``False``.
        is_staff:         Always ``False``.
        is_active:        Always ``False``.
        id:               Always ``None``.
    """

    is_authenticated: bool = False
    is_admin: bool = False
    is_staff: bool = False
    is_active: bool = False
    id: None = None

    def __repr__(self) -> str:
        return "AnonymousUser"

    def __bool__(self) -> bool:
        """AnonymousUser is falsy — ``if request.user`` works naturally."""
        return False
