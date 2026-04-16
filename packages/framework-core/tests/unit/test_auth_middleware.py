"""Unit tests for AuthenticationMiddleware.

Note: no ``from __future__ import annotations`` here — some helpers are defined
locally and referenced in annotations; string annotations would break
``get_type_hints`` resolution.
"""

from typing import Any

import pytest
from framework.auth.anonymous import AnonymousUser
from framework.auth.base import BaseAuthentication
from framework.auth.dependencies import CurrentUser, get_request_auth, get_request_user
from framework.auth.middleware import AuthenticationMiddleware
from framework.exceptions.http import AuthenticationFailed
from framework.resolution import build_plan
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

# ---------------------------------------------------------------------------
# Fake user objects
# ---------------------------------------------------------------------------

class FakeUser:
    def __init__(self, username: str, is_authenticated: bool = True) -> None:
        self.username = username
        self.is_authenticated = is_authenticated
        self.is_admin = False


# ---------------------------------------------------------------------------
# Concrete backends used in tests
# ---------------------------------------------------------------------------

class SuccessBackend(BaseAuthentication):
    """Always returns a hardcoded user."""

    def __init__(self, user: Any, auth_ctx: Any = "token") -> None:
        self._user = user
        self._auth_ctx = auth_ctx

    async def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        return self._user, self._auth_ctx


class NullBackend(BaseAuthentication):
    """Never recognises any request."""

    async def authenticate(self, request: Request) -> None:
        return None


class FailBackend(BaseAuthentication):
    """Always raises AuthenticationFailed."""

    def __init__(self, header: str | None = None) -> None:
        self._header = header

    async def authenticate(self, request: Request) -> None:
        raise AuthenticationFailed("bad credentials")

    def authenticate_header(self, request: Request) -> str | None:
        return self._header


class HeaderBackend(BaseAuthentication):
    """Authenticates requests with X-User header."""

    async def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        name = request.headers.get("x-user")
        if name is None:
            return None
        return FakeUser(name), "header-auth"


# ---------------------------------------------------------------------------
# App builder helpers
# ---------------------------------------------------------------------------

def _app_with_backends(*backends: BaseAuthentication) -> Any:
    """Build a minimal Starlette app wrapped with middleware using given backends."""

    async def endpoint(request: Request) -> JSONResponse:
        user = request.scope.get("user", AnonymousUser())
        auth = request.scope.get("auth")
        return JSONResponse({
            "user_type": type(user).__name__,
            "username": getattr(user, "username", None),
            "auth": str(auth),
            "is_authenticated": getattr(user, "is_authenticated", False),
        })

    routes = [Route("/", endpoint)]
    app = Starlette(routes=routes)

    # Manually inject backends (bypassing settings import)
    mw = AuthenticationMiddleware(app)
    mw._backends = list(backends)
    return mw


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestAuthenticationMiddleware:
    def test_successful_backend_sets_user(self) -> None:
        user = FakeUser("alice")
        app = _app_with_backends(SuccessBackend(user))
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["user_type"] == "FakeUser"
        assert data["username"] == "alice"
        assert data["is_authenticated"] is True

    def test_all_null_backends_gives_anonymous(self) -> None:
        app = _app_with_backends(NullBackend(), NullBackend())
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["user_type"] == "AnonymousUser"
        assert data["is_authenticated"] is False

    def test_no_backends_gives_anonymous(self) -> None:
        app = _app_with_backends()
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.status_code == 200
        assert resp.json()["user_type"] == "AnonymousUser"

    def test_failed_backend_returns_401(self) -> None:
        app = _app_with_backends(FailBackend())
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/")
        assert resp.status_code == 401
        assert resp.json()["error"] == "AuthenticationFailed"

    def test_failed_backend_with_www_authenticate_header(self) -> None:
        app = _app_with_backends(FailBackend(header='Bearer realm="api"'))
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/")
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == 'Bearer realm="api"'

    def test_first_successful_backend_wins(self) -> None:
        alice = FakeUser("alice")
        bob = FakeUser("bob")
        app = _app_with_backends(SuccessBackend(alice), SuccessBackend(bob))
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.json()["username"] == "alice"

    def test_null_then_success(self) -> None:
        user = FakeUser("carol")
        app = _app_with_backends(NullBackend(), SuccessBackend(user))
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.json()["username"] == "carol"

    def test_header_backend_uses_request(self) -> None:
        app = _app_with_backends(HeaderBackend())
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/", headers={"X-User": "dave"})
        assert resp.json()["username"] == "dave"

    def test_header_backend_absent_gives_anonymous(self) -> None:
        app = _app_with_backends(HeaderBackend())
        client = TestClient(app, raise_server_exceptions=True)
        resp = client.get("/")
        assert resp.json()["user_type"] == "AnonymousUser"

    def test_non_http_scope_passes_through(self) -> None:
        user = FakeUser("eve")
        app = _app_with_backends(SuccessBackend(user))
        with TestClient(app, raise_server_exceptions=True):
            pass


class TestCurrentUserDependency:
    def test_current_user_resolves_as_depends_slot(self) -> None:
        # CurrentUser is Annotated[Any, Depends(get_request_user)].
        # build_plan must classify it as a 'depends' slot.
        async def handler(user: CurrentUser) -> dict:  # type: ignore[type-arg]
            return {"username": getattr(user, "username", "anon")}

        plan = build_plan(handler, "/")
        assert any(s.owner == "depends" for s in plan.slots)

    @pytest.mark.anyio
    async def test_current_user_returns_anonymous_without_middleware(self) -> None:
        scope: dict = {
            "type": "http", "method": "GET", "path": "/",
            "headers": [], "query_string": b"",
        }
        request = Request(scope)
        user = await get_request_user(request)
        assert isinstance(user, AnonymousUser)

    @pytest.mark.anyio
    async def test_current_user_returns_set_user(self) -> None:
        fake_user = FakeUser("frank")
        scope: dict = {
            "type": "http", "method": "GET", "path": "/",
            "headers": [], "query_string": b"",
            "user": fake_user,
        }
        request = Request(scope)
        user = await get_request_user(request)
        assert user is fake_user

    @pytest.mark.anyio
    async def test_current_auth_returns_none_without_middleware(self) -> None:
        scope: dict = {
            "type": "http", "method": "GET", "path": "/",
            "headers": [], "query_string": b"",
        }
        request = Request(scope)
        auth = await get_request_auth(request)
        assert auth is None

    @pytest.mark.anyio
    async def test_current_auth_returns_auth_context(self) -> None:
        scope: dict = {
            "type": "http", "method": "GET", "path": "/",
            "headers": [], "query_string": b"",
            "auth": "my-token-ctx",
        }
        request = Request(scope)
        auth = await get_request_auth(request)
        assert auth == "my-token-ctx"
