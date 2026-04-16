"""Unit tests for permission composition (AND, OR, NOT) and ViewSet enforcement."""

from __future__ import annotations

from typing import Any

import pytest
from framework.permissions.base import BasePermission
from framework.permissions.builtins import AllowAny, IsAdminUser, IsAuthenticated
from framework.permissions.composed import AND, NOT, OR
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
    is_admin = True
    is_staff = False


class AnonUser:
    is_authenticated = False
    is_admin = False


# ---------------------------------------------------------------------------
# AND
# ---------------------------------------------------------------------------

class TestAND:
    @pytest.mark.anyio
    async def test_both_allow_passes(self) -> None:
        perm = AND(AllowAny(), AllowAny())
        assert await perm.has_permission(_make_request(user=AuthUser()), None) is True

    @pytest.mark.anyio
    async def test_first_denies_short_circuits(self) -> None:
        called = []

        class TrackingPerm(BasePermission):
            async def has_permission(self, request: Request, view: Any) -> bool:
                called.append("B")
                return True

        perm = AND(IsAuthenticated(), TrackingPerm())
        result = await perm.has_permission(_make_request(user=AnonUser()), None)
        assert result is False
        assert "B" not in called  # short-circuit: B not evaluated

    @pytest.mark.anyio
    async def test_second_denies_fails(self) -> None:
        perm = AND(AllowAny(), IsAdminUser())
        user = type("U", (), {"is_authenticated": True, "is_admin": False, "is_staff": False})()
        assert await perm.has_permission(_make_request(user=user), None) is False

    @pytest.mark.anyio
    async def test_operator_overload(self) -> None:
        perm = IsAuthenticated() & AllowAny()
        assert isinstance(perm, AND)

    @pytest.mark.anyio
    async def test_object_permission_both_must_pass(self) -> None:
        class DenyObj(BasePermission):
            async def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
                return False

        perm = AND(AllowAny(), DenyObj())
        result = await perm.has_object_permission(_make_request(), None, object())
        assert result is False


# ---------------------------------------------------------------------------
# OR
# ---------------------------------------------------------------------------

class TestOR:
    @pytest.mark.anyio
    async def test_first_allows_short_circuits(self) -> None:
        called = []

        class TrackingPerm(BasePermission):
            async def has_permission(self, request: Request, view: Any) -> bool:
                called.append("B")
                return False

        perm = OR(AllowAny(), TrackingPerm())
        result = await perm.has_permission(_make_request(), None)
        assert result is True
        assert "B" not in called

    @pytest.mark.anyio
    async def test_first_denies_second_checked(self) -> None:
        perm = OR(IsAdminUser(), AllowAny())
        result = await perm.has_permission(_make_request(user=AnonUser()), None)
        assert result is True

    @pytest.mark.anyio
    async def test_both_deny_fails(self) -> None:
        perm = OR(IsAuthenticated(), IsAdminUser())
        result = await perm.has_permission(_make_request(user=AnonUser()), None)
        assert result is False

    @pytest.mark.anyio
    async def test_operator_overload(self) -> None:
        perm = AllowAny() | IsAuthenticated()
        assert isinstance(perm, OR)


# ---------------------------------------------------------------------------
# NOT
# ---------------------------------------------------------------------------

class TestNOT:
    @pytest.mark.anyio
    async def test_inverts_allow(self) -> None:
        perm = NOT(AllowAny())
        assert await perm.has_permission(_make_request(), None) is False

    @pytest.mark.anyio
    async def test_inverts_deny(self) -> None:
        perm = NOT(IsAuthenticated())
        assert await perm.has_permission(_make_request(user=AnonUser()), None) is True

    @pytest.mark.anyio
    async def test_operator_overload(self) -> None:
        perm = ~IsAuthenticated()
        assert isinstance(perm, NOT)

    @pytest.mark.anyio
    async def test_object_permission_inverted(self) -> None:
        class AlwaysDenyObj(BasePermission):
            async def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
                return False

        perm = NOT(AlwaysDenyObj())
        result = await perm.has_object_permission(_make_request(), None, object())
        assert result is True


# ---------------------------------------------------------------------------
# Nesting
# ---------------------------------------------------------------------------

class TestNestedComposition:
    @pytest.mark.anyio
    async def test_nested_and_or(self) -> None:
        # (IsAuthenticated & IsAdminUser) | AllowAny — always true
        perm = (IsAuthenticated() & IsAdminUser()) | AllowAny()
        assert await perm.has_permission(_make_request(user=AnonUser()), None) is True

    @pytest.mark.anyio
    async def test_nested_not_and(self) -> None:
        # ~AllowAny & AllowAny => False & True => False
        perm = ~AllowAny() & AllowAny()
        assert await perm.has_permission(_make_request(), None) is False


# ---------------------------------------------------------------------------
# ViewSet permission enforcement
# ---------------------------------------------------------------------------

class TestViewSetPermissions:
    @pytest.mark.anyio
    async def test_check_permissions_passes_with_allow_any(self) -> None:
        from framework.rest.viewset import ViewSet
        from starlette.requests import Request

        class MyVS(ViewSet):
            permission_classes = (AllowAny,)

        scope: dict = {
            "type": "http", "method": "GET", "path": "/", "headers": [], "query_string": b""
        }
        vs = MyVS(Request(scope))
        await vs.check_permissions()  # should not raise

    @pytest.mark.anyio
    async def test_check_permissions_raises_permission_denied(self) -> None:
        from framework.exceptions.http import PermissionDenied
        from framework.rest.viewset import ViewSet

        class MyVS(ViewSet):
            permission_classes = (IsAuthenticated,)

        scope: dict = {
            "type": "http", "method": "GET", "path": "/", "headers": [], "query_string": b""
        }
        vs = MyVS(Request(scope))
        with pytest.raises(PermissionDenied):
            await vs.check_permissions()

    @pytest.mark.anyio
    async def test_check_object_permissions_with_custom_perm(self) -> None:
        from framework.exceptions.http import PermissionDenied
        from framework.rest.viewset import ViewSet

        class IsOwner(BasePermission):
            async def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
                return False

        class MyVS(ViewSet):
            permission_classes = (IsOwner,)

        scope: dict = {
            "type": "http", "method": "GET", "path": "/", "headers": [], "query_string": b""
        }
        vs = MyVS(Request(scope))
        with pytest.raises(PermissionDenied):
            await vs.check_object_permissions(object())

    @pytest.mark.anyio
    async def test_no_permissions_allows_all(self) -> None:
        from framework.rest.viewset import ViewSet

        class MyVS(ViewSet):
            permission_classes = ()

        scope: dict = {
            "type": "http", "method": "GET", "path": "/", "headers": [], "query_string": b""
        }
        vs = MyVS(Request(scope))
        # Should not raise; no permissions = allow all
        await vs.check_permissions()
        await vs.check_object_permissions(object())
