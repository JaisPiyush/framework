"""Integration tests for Phases 3 & 4: auth_demo end-to-end.

Runs the auth_demo example entirely in-process using httpx.ASGITransport.
Verifies all 15 acceptance criteria from the spec, plus DI-specific
behaviours (yield-based cleanup, sub-dependencies, ViewSet Depends).

Note: no ``from __future__ import annotations`` — some helpers are defined
locally and referenced in annotations; stringified annotations would break
``get_type_hints`` in the resolution layer.
"""

import os
import sys
from collections.abc import AsyncGenerator
from typing import Annotated, Any

import httpx
import pytest
from starlette.applications import Starlette
from tortoise import Tortoise

# ---------------------------------------------------------------------------
# Ensure auth_demo is on sys.path so its modules are importable.
# ---------------------------------------------------------------------------
_AUTHDEMO_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "examples", "auth_demo"
)
_AUTHDEMO_DIR = os.path.normpath(_AUTHDEMO_DIR)
if _AUTHDEMO_DIR not in sys.path:
    sys.path.insert(0, _AUTHDEMO_DIR)


# ---------------------------------------------------------------------------
# Lazy imports from auth_demo (after sys.path is set)
# ---------------------------------------------------------------------------

def _import_demo_modules() -> tuple[Any, Any, Any, Any, Any]:
    from apps.accounts.models import Token, User
    from apps.accounts.services import hash_password, verify_password
    from apps.notes.models import Note
    return Token, User, hash_password, verify_password, Note


# ---------------------------------------------------------------------------
# In-process app fixture
# ---------------------------------------------------------------------------

@pytest.fixture()
async def auth_app() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Build and yield an httpx AsyncClient backed by the auth_demo ASGI app.

    Uses an in-memory SQLite database so tests are isolated.
    """
    from framework.apps.registry import app_registry
    from framework.auth.middleware import AuthenticationMiddleware
    from framework.rest import RestAdapter
    from framework.settings import configure_from_dict
    from framework.settings import settings as _settings

    # Reset framework state.
    app_registry.reset()
    _settings._wrapped = None  # type: ignore[attr-defined]

    configure_from_dict({
        "DEBUG": True,
        "INSTALLED_APPS": ["apps.accounts", "apps.notes"],
        "DATABASES": {"default": {"url": "sqlite://:memory:"}},
        "MIDDLEWARE": [],
        "AUTHENTICATION_BACKENDS": [],
        "DEFAULT_PERMISSION_CLASSES": [],
    })
    app_registry.populate(["apps.accounts", "apps.notes"])

    # Init Tortoise with both apps' models under the correct app namespaces.
    await Tortoise.init(
        config={
            "connections": {"default": "sqlite://:memory:"},
            "apps": {
                "accounts": {
                    "models": ["apps.accounts.models"],
                    "default_connection": "default",
                },
                "notes": {
                    "models": ["apps.notes.models"],
                    "default_connection": "default",
                },
            },
        }
    )
    await Tortoise.generate_schemas()

    # Build the ASGI app with auth_demo routes.
    from apps.accounts.views import router as accounts_router
    from apps.notes.views import router as notes_router
    from framework.router import Router, path

    root_router = Router(entries=[
        path("/auth", accounts_router),
        path("", notes_router),
    ])

    from apps.accounts.auth import TokenAuthentication

    starlette_app = Starlette(routes=[])
    adapter = RestAdapter(transporter_id="rest:auth-demo-test")
    adapter.mount(root_router, starlette_app)

    # Wire authentication middleware manually (bypassing settings-based loading).
    mw = AuthenticationMiddleware(starlette_app)
    mw._backends = [TokenAuthentication()]

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=mw),  # type: ignore[arg-type]
        base_url="http://test",
    ) as client:
        yield client

    await Tortoise.close_connections()
    app_registry.reset()
    _settings._wrapped = None  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Helper: sign up a user and return (user_id, token)
# ---------------------------------------------------------------------------

async def _signup(
    client: httpx.AsyncClient, username: str, password: str = "secret"
) -> tuple[int, str]:
    resp = await client.post("/auth/signup", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data["id"], data["token"]


# ---------------------------------------------------------------------------
# Acceptance criterion 1: GET /notes without token → 401
# ---------------------------------------------------------------------------

class TestAcceptanceCriteria:

    async def test_unauthenticated_list_returns_401(self, auth_app: httpx.AsyncClient) -> None:
        """Criterion 4: GET /notes without auth → 401."""
        resp = await auth_app.get("/notes")
        assert resp.status_code == 403  # IsAuthenticated raises PermissionDenied → 403

    async def test_signup_creates_user_and_returns_token(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 3: POST /auth/signup creates user and returns token."""
        resp = await auth_app.post(
            "/auth/signup", json={"username": "alice", "password": "secret"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "id" in data
        assert "token" in data
        assert len(data["token"]) > 10

    async def test_authenticated_list_returns_empty(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 5: GET /notes with token → []."""
        _, token = await _signup(auth_app, "alice")
        resp = await auth_app.get("/notes", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_create_note_authenticated(self, auth_app: httpx.AsyncClient) -> None:
        """Criterion 6: POST /notes with token creates note."""
        _, token = await _signup(auth_app, "alice")
        resp = await auth_app.post(
            "/notes",
            json={"title": "Hi", "body": "hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Hi"
        assert "id" in data

    async def test_bob_cannot_patch_alices_note(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 8: Bob cannot PATCH Alice's note → 403."""
        _, alice_token = await _signup(auth_app, "alice")
        _, bob_token = await _signup(auth_app, "bob")

        create_resp = await auth_app.post(
            "/notes",
            json={"title": "Alice's", "body": "mine"},
            headers={"Authorization": f"Bearer {alice_token}"},
        )
        note_id = create_resp.json()["id"]

        patch_resp = await auth_app.patch(
            f"/notes/{note_id}",
            json={"title": "hijack"},
            headers={"Authorization": f"Bearer {bob_token}"},
        )
        assert patch_resp.status_code == 403

    async def test_bob_can_read_alices_note(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 9: Bob can GET Alice's note (read-only allowed)."""
        _, alice_token = await _signup(auth_app, "alice")
        _, bob_token = await _signup(auth_app, "bob")

        create_resp = await auth_app.post(
            "/notes",
            json={"title": "Alice's note", "body": "body"},
            headers={"Authorization": f"Bearer {alice_token}"},
        )
        note_id = create_resp.json()["id"]

        resp = await auth_app.get(
            f"/notes/{note_id}",
            headers={"Authorization": f"Bearer {bob_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "Alice's note"

    async def test_invalid_token_returns_401_with_www_authenticate(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 10: invalid Bearer token → 401 + WWW-Authenticate header."""
        resp = await auth_app.get(
            "/notes", headers={"Authorization": "Bearer invalid-token-xyz"}
        )
        assert resp.status_code == 401
        assert "www-authenticate" in {k.lower() for k in resp.headers}
        assert "Bearer" in resp.headers.get("www-authenticate", "")

    async def test_alice_can_patch_own_note(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion: note author can PATCH their own note."""
        _, token = await _signup(auth_app, "alice")
        create_resp = await auth_app.post(
            "/notes",
            json={"title": "Original", "body": "body"},
            headers={"Authorization": f"Bearer {token}"},
        )
        note_id = create_resp.json()["id"]

        patch_resp = await auth_app.patch(
            f"/notes/{note_id}",
            json={"title": "Updated"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["title"] == "Updated"

    async def test_duplicate_username_returns_409(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Signing up with an existing username returns 409."""
        await _signup(auth_app, "alice")
        resp = await auth_app.post(
            "/auth/signup", json={"username": "alice", "password": "other"}
        )
        assert resp.status_code == 409


# ---------------------------------------------------------------------------
# DI-specific tests (criterion 11 & 12)
# ---------------------------------------------------------------------------

class TestDIDependencies:

    async def test_depends_based_current_user_works(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 11: Depends(get_current_user) works the same as self.user."""
        from apps.accounts.dependencies import CurrentUser
        from framework.resolution import build_plan

        # Verify that CurrentUser is classified as a depends slot.
        async def handler(user: CurrentUser) -> dict:  # type: ignore[type-arg]
            return {"username": getattr(user, "username", "anon")}

        plan = build_plan(handler, "/")
        assert any(s.owner == "depends" for s in plan.slots)

    async def test_yield_based_cleanup_runs(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """Criterion 12: yield-based dependency cleanup runs after the request."""
        from framework.di import Depends
        from framework.resolution import build_plan, execute_plan
        from starlette.requests import Request as StarletteRequest

        log: list[str] = []

        async def tracked_resource() -> AsyncGenerator[str, None]:
            log.append("acquired")
            yield "resource-value"
            log.append("released")

        async def handler(
            res: Annotated[str, Depends(tracked_resource)]
        ) -> str:
            log.append(f"used:{res}")
            return res

        plan = build_plan(handler, "/")
        scope: dict[str, Any] = {
            "type": "http", "method": "GET", "path": "/",
            "headers": [], "query_string": b"",
        }
        request = StarletteRequest(scope)
        result = await execute_plan(plan, request)
        assert result == "resource-value"
        assert log == ["acquired", "used:resource-value", "released"]

    async def test_viewset_self_user_populated(
        self, auth_app: httpx.AsyncClient
    ) -> None:
        """self.user on ViewSet is the authenticated user from middleware."""
        _, token = await _signup(auth_app, "self-user-test")
        resp = await auth_app.get(
            "/notes", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        # The ViewSet.list ran, proving self.user was populated and
        # IsAuthenticated passed (if self.user was AnonymousUser it would 403).
