"""Unit tests for built-in permission classes."""

from __future__ import annotations

from typing import Any

import pytest
from starlette.requests import Request


def _make_request(method: str = "GET", user: Any = None) -> Request:
    scope: dict = {
        "type": "http",
        "method": method,
        "path": "/",
        "headers": [],
        "query_string": b"",
    }
    if user is not None:
        scope["user"] = user
    return Request(scope)


class AuthUser:
    is_authenticated = True
    is_admin = False
    is_staff = False


class AdminUser:
    is_authenticated = True
    is_admin = True
    is_staff = False


class StaffUser:
    is_authenticated = True
    is_admin = False
    is_staff = True


class NoAttrsUser:
    """User object with no auth-related attributes."""
    pass


# ---------------------------------------------------------------------------
# AllowAny
# ---------------------------------------------------------------------------

class TestAllowAny:
    @pytest.mark.anyio
    async def test_always_allows(self) -> None:
        from framework.permissions.builtins import AllowAny

        perm = AllowAny()
        assert await perm.has_permission(_make_request(), None) is True

    @pytest.mark.anyio
    async def test_object_permission_always_allows(self) -> None:
        from framework.permissions.builtins import AllowAny

        perm = AllowAny()
        assert await perm.has_object_permission(_make_request(), None, object()) is True


# ---------------------------------------------------------------------------
# IsAuthenticated
# ---------------------------------------------------------------------------

class TestIsAuthenticated:
    @pytest.mark.anyio
    async def test_authenticated_user_passes(self) -> None:
        from framework.permissions.builtins import IsAuthenticated

        perm = IsAuthenticated()
        assert await perm.has_permission(_make_request(user=AuthUser()), None) is True

    @pytest.mark.anyio
    async def test_anonymous_user_denied(self) -> None:
        from framework.auth.anonymous import AnonymousUser
        from framework.permissions.builtins import IsAuthenticated

        perm = IsAuthenticated()
        assert await perm.has_permission(_make_request(user=AnonymousUser()), None) is False

    @pytest.mark.anyio
    async def test_no_user_in_scope_denied(self) -> None:
        from framework.permissions.builtins import IsAuthenticated

        perm = IsAuthenticated()
        assert await perm.has_permission(_make_request(), None) is False

    @pytest.mark.anyio
    async def test_user_without_attribute_denied(self) -> None:
        from framework.permissions.builtins import IsAuthenticated

        perm = IsAuthenticated()
        assert await perm.has_permission(_make_request(user=NoAttrsUser()), None) is False


# ---------------------------------------------------------------------------
# IsAdminUser
# ---------------------------------------------------------------------------

class TestIsAdminUser:
    @pytest.mark.anyio
    async def test_admin_user_passes(self) -> None:
        from framework.permissions.builtins import IsAdminUser

        perm = IsAdminUser()
        assert await perm.has_permission(_make_request(user=AdminUser()), None) is True

    @pytest.mark.anyio
    async def test_staff_user_passes(self) -> None:
        from framework.permissions.builtins import IsAdminUser

        perm = IsAdminUser()
        assert await perm.has_permission(_make_request(user=StaffUser()), None) is True

    @pytest.mark.anyio
    async def test_regular_user_denied(self) -> None:
        from framework.permissions.builtins import IsAdminUser

        perm = IsAdminUser()
        assert await perm.has_permission(_make_request(user=AuthUser()), None) is False

    @pytest.mark.anyio
    async def test_anonymous_denied(self) -> None:
        from framework.auth.anonymous import AnonymousUser
        from framework.permissions.builtins import IsAdminUser

        perm = IsAdminUser()
        assert await perm.has_permission(_make_request(user=AnonymousUser()), None) is False


# ---------------------------------------------------------------------------
# IsAuthenticatedOrReadOnly
# ---------------------------------------------------------------------------

class TestIsAuthenticatedOrReadOnly:
    @pytest.mark.anyio
    @pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS"])
    async def test_safe_methods_always_pass(self, method: str) -> None:
        from framework.auth.anonymous import AnonymousUser
        from framework.permissions.builtins import IsAuthenticatedOrReadOnly

        perm = IsAuthenticatedOrReadOnly()
        assert await perm.has_permission(
            _make_request(method=method, user=AnonymousUser()), None
        ) is True

    @pytest.mark.anyio
    @pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
    async def test_write_methods_require_auth(self, method: str) -> None:
        from framework.auth.anonymous import AnonymousUser
        from framework.permissions.builtins import IsAuthenticatedOrReadOnly

        perm = IsAuthenticatedOrReadOnly()
        assert await perm.has_permission(
            _make_request(method=method, user=AnonymousUser()), None
        ) is False

    @pytest.mark.anyio
    async def test_authenticated_user_can_write(self) -> None:
        from framework.permissions.builtins import IsAuthenticatedOrReadOnly

        perm = IsAuthenticatedOrReadOnly()
        assert await perm.has_permission(
            _make_request(method="POST", user=AuthUser()), None
        ) is True


# ---------------------------------------------------------------------------
# SAFE_METHODS constant
# ---------------------------------------------------------------------------

class TestSafeMethods:
    def test_includes_get_head_options(self) -> None:
        from framework.permissions.builtins import SAFE_METHODS

        assert "GET" in SAFE_METHODS
        assert "HEAD" in SAFE_METHODS
        assert "OPTIONS" in SAFE_METHODS
