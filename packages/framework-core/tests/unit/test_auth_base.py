"""Unit tests for AnonymousUser and BaseAuthentication contract."""

from __future__ import annotations

import pytest
from framework.auth.anonymous import AnonymousUser
from framework.auth.base import BaseAuthentication
from framework.exceptions.http import AuthenticationFailed


class TestAnonymousUser:
    def test_is_authenticated_false(self) -> None:
        u = AnonymousUser()
        assert u.is_authenticated is False

    def test_is_admin_false(self) -> None:
        assert AnonymousUser().is_admin is False

    def test_is_staff_false(self) -> None:
        assert AnonymousUser().is_staff is False

    def test_is_active_false(self) -> None:
        assert AnonymousUser().is_active is False

    def test_id_is_none(self) -> None:
        assert AnonymousUser().id is None

    def test_bool_is_false(self) -> None:
        assert not AnonymousUser()

    def test_repr(self) -> None:
        assert repr(AnonymousUser()) == "AnonymousUser"


class TestBaseAuthentication:
    def test_cannot_instantiate_directly(self) -> None:
        with pytest.raises(TypeError):
            BaseAuthentication()  # type: ignore[abstract]

    def test_authenticate_header_default_none(self) -> None:
        from starlette.requests import Request

        class NullAuth(BaseAuthentication):
            async def authenticate(self, request: Request):  # type: ignore[override]
                return None

        scope: dict = {
            "type": "http", "method": "GET", "path": "/", "headers": [], "query_string": b""
        }
        request = Request(scope)
        auth = NullAuth()
        assert auth.authenticate_header(request) is None

    def test_authentication_failed_exception(self) -> None:
        exc = AuthenticationFailed("bad token")
        assert exc.message == "bad token"
        from framework.exceptions.base import ErrorStatus
        assert exc.status == ErrorStatus.UNAUTHENTICATED

    def test_authentication_failed_default_message(self) -> None:
        exc = AuthenticationFailed()
        assert "invalid" in exc.message.lower()
