"""Integration test: boots the full framework stack and verifies Phase 1 smoke test endpoints."""

import httpx
import pytest
from framework.exceptions import NotFound
from framework.manager import Manager
from framework.orm.init import close_tortoise, init_tortoise
from framework.rest import RestAdapter
from framework.router import Router
from framework.router.base import RouteRecord
from framework.settings import configure_from_dict
from framework.settings import settings as global_settings
from framework.transport import TransportTag, get_transport_tag
from framework.validation import Schema
from starlette.applications import Starlette
from starlette.testclient import TestClient

# ---------------------------------------------------------------------------
# Module-level schemas (must be at module scope so get_type_hints() can resolve them)
# ---------------------------------------------------------------------------

class EchoIn(Schema):
    """Input payload for /echo."""

    message: str


class EchoOut(Schema):
    """Output payload for /echo."""

    message: str
    length: int


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def test_settings() -> dict:  # type: ignore[type-arg]
    """Standard settings dict for Phase 1 integration tests."""
    return {
        "DEBUG": True,
        "INSTALLED_APPS": [],
        "DATABASES": {"default": {"url": "sqlite://:memory:"}},
        "TRANSPORTS": ["framework.rest.RestAdapter"],
    }


@pytest.fixture()
async def tortoise_init(test_settings):  # type: ignore[no-untyped-def]
    """Initialize and tear down Tortoise for tests that need DB access."""
    configure_from_dict(test_settings)
    await init_tortoise(global_settings)
    yield
    await close_tortoise()


@pytest.fixture()
def smoke_router() -> Router:
    """The same router as examples/smoke_test/main.py."""
    router = Router()

    @router.post("/echo")
    async def echo(payload: EchoIn) -> EchoOut:
        return EchoOut(message=payload.message, length=len(payload.message))

    @router.get("/health")
    async def health() -> dict:  # type: ignore[type-arg]
        return {"status": "ok"}

    @router.get("/items/{item_id}")
    async def get_item(item_id: int) -> dict:  # type: ignore[type-arg]
        return {"item_id": item_id, "squared": item_id * item_id}

    @router.get("/raises")
    async def raises_not_found() -> dict:  # type: ignore[type-arg]
        raise NotFound("resource not found")

    return router


@pytest.fixture()
def app(test_settings, smoke_router):  # type: ignore[no-untyped-def]
    """Build a Starlette ASGI app with the smoke router mounted via RestAdapter."""
    configure_from_dict(test_settings)
    starlette_app = Starlette(routes=[])
    adapter = RestAdapter(transporter_id="rest:test")
    adapter.mount(smoke_router, starlette_app)
    return starlette_app


@pytest.fixture()
def client(app):  # type: ignore[no-untyped-def]
    """Synchronous test client for the smoke app."""
    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# Endpoint tests
# ---------------------------------------------------------------------------

class TestSmokeEndpoints:
    def test_health_returns_200(self, client):  # type: ignore[no-untyped-def]
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_echo_returns_message_and_length(self, client):  # type: ignore[no-untyped-def]
        resp = client.post("/echo", json={"message": "hi"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["message"] == "hi"
        assert data["length"] == 2

    def test_items_path_coercion(self, client):  # type: ignore[no-untyped-def]
        resp = client.get("/items/7")
        assert resp.status_code == 200
        data = resp.json()
        assert data["item_id"] == 7
        assert data["squared"] == 49

    def test_items_invalid_path_param_returns_422(self, client):  # type: ignore[no-untyped-def]
        resp = client.get("/items/notanumber")
        assert resp.status_code == 422
        body = resp.json()
        assert "error" in body

    def test_unknown_path_returns_404(self, client):  # type: ignore[no-untyped-def]
        resp = client.get("/unknown")
        assert resp.status_code == 404

    def test_handler_raising_not_found_returns_404_json(self, client):  # type: ignore[no-untyped-def]
        resp = client.get("/raises")
        assert resp.status_code == 404
        body = resp.json()
        assert body["error"] == "NotFound"
        assert "resource not found" in body["message"]

    def test_echo_empty_body_returns_422(self, client):  # type: ignore[no-untyped-def]
        resp = client.post("/echo", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Transport tag tests
# ---------------------------------------------------------------------------

class TestTransportTagging:
    def test_request_tagged_with_rest(self, test_settings):  # type: ignore[no-untyped-def]
        from starlette.requests import Request
        from starlette.responses import JSONResponse

        tag_holder: list[TransportTag] = []

        async def capture(request: Request) -> JSONResponse:
            tag = get_transport_tag(request)
            tag_holder.append(tag)
            return JSONResponse({"ok": True})

        configure_from_dict(test_settings)
        r = Router()
        r._routes.append(
            RouteRecord(path="/tag-test", methods=("GET",), endpoint=capture, name=None)
        )
        starlette_app = Starlette(routes=[])
        adapter = RestAdapter(transporter_id="rest:tag-test")
        adapter.mount(r, starlette_app)

        client = TestClient(starlette_app)
        client.get("/tag-test")
        assert len(tag_holder) == 1
        assert tag_holder[0].transport == "rest"
        assert tag_holder[0].transporter == "rest:tag-test"


# ---------------------------------------------------------------------------
# Manager bootstrap tests
# ---------------------------------------------------------------------------

class TestManagerBootstrap:
    async def test_bootstrap_is_idempotent(self, test_settings):  # type: ignore[no-untyped-def]
        configure_from_dict(test_settings)
        mgr = Manager()
        await mgr.bootstrap()
        await mgr.bootstrap()  # second call is no-op
        assert mgr._bootstrapped is True
        await mgr.shutdown()

    async def test_shutdown_clears_bootstrapped(self, test_settings):  # type: ignore[no-untyped-def]
        configure_from_dict(test_settings)
        mgr = Manager()
        await mgr.bootstrap()
        assert mgr._bootstrapped is True
        await mgr.shutdown()
        assert mgr._bootstrapped is False

    def test_run_unknown_command_exits(self, test_settings):  # type: ignore[no-untyped-def]
        configure_from_dict(test_settings)
        mgr = Manager()
        mgr._router = Router()
        mgr._settings = test_settings
        with pytest.raises(SystemExit) as exc_info:
            mgr.run(argv=["unknown-command"])
        assert exc_info.value.code == 2

    def test_run_empty_argv_calls_runserver(self, test_settings, monkeypatch):  # type: ignore[no-untyped-def]
        """Verify runserver is called (mock uvicorn.run)."""
        configure_from_dict(test_settings)
        import uvicorn

        called: list[bool] = []

        def fake_run(*args, **kwargs):  # type: ignore[no-untyped-def]
            called.append(True)

        monkeypatch.setattr(uvicorn, "run", fake_run)
        mgr = Manager()
        mgr.run(router=Router(), settings=test_settings, argv=[])
        assert called


# ---------------------------------------------------------------------------
# Async httpx integration test (validates ASGI transport)
# ---------------------------------------------------------------------------

class TestAsyncHttpx:
    async def test_health_via_asgi_transport(self, app):  # type: ignore[no-untyped-def]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.get("/health")
            assert resp.status_code == 200
            assert resp.json() == {"status": "ok"}

    async def test_echo_via_asgi_transport(self, app):  # type: ignore[no-untyped-def]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.post("/echo", json={"message": "hello"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["message"] == "hello"
            assert data["length"] == 5

    async def test_items_via_asgi_transport(self, app):  # type: ignore[no-untyped-def]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            resp = await client.get("/items/5")
            assert resp.status_code == 200
            data = resp.json()
            assert data == {"item_id": 5, "squared": 25}
