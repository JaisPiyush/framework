"""Tests for framework.resolution."""

import uuid

import pytest
from framework.resolution import HandlerConfigurationError, build_plan
from framework.validation import Schema
from starlette.requests import Request
from starlette.testclient import TestClient

# ---------------------------------------------------------------------------
# build_plan tests
# ---------------------------------------------------------------------------

class TestBuildPlan:
    def test_simple_no_params(self):
        async def handler() -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert len(plan.slots) == 0
        assert plan.return_schema is None
        assert plan.is_method is False

    def test_request_param(self):
        async def handler(request: Request) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert plan.slots[0].owner == "request"
        assert "rest" in plan.transports
        assert "grpc" not in plan.transports

    def test_path_param_int(self):
        async def handler(item_id: int) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/items/{item_id}")
        slot = plan.slots[0]
        assert slot.owner == "path"
        assert slot.name == "item_id"
        assert slot.annotation is int

    def test_path_param_uuid(self):
        async def handler(resource_id: uuid.UUID) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/resources/{resource_id}")
        slot = plan.slots[0]
        assert slot.owner == "path"
        assert slot.annotation is uuid.UUID

    def test_body_param(self):
        class Payload(Schema):
            name: str

        async def handler(payload: Payload) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        slot = plan.slots[0]
        assert slot.owner == "body"
        assert slot.pydantic_model is Payload

    def test_query_param_str(self):
        async def handler(q: str = "") -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/search")
        slot = plan.slots[0]
        assert slot.owner == "query"
        assert slot.required is False

    def test_query_param_required(self):
        async def handler(q: str) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/search")
        slot = plan.slots[0]
        assert slot.required is True

    def test_return_schema_detected(self):
        class Out(Schema):
            value: int

        async def handler() -> Out:
            return Out(value=1)

        plan = build_plan(handler, "/")
        assert plan.return_schema is Out

    def test_unresolvable_param_raises(self):
        async def handler(x: object) -> None:
            pass

        with pytest.raises(HandlerConfigurationError, match="cannot classify parameter 'x'"):
            build_plan(handler, "/")

    def test_full_transport_set_without_request(self):
        async def handler() -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert plan.transports == frozenset({"rest", "graphql", "grpc", "task"})

    def test_rest_only_with_request_param(self):
        async def handler(request: Request) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert plan.transports == frozenset({"rest"})

    def test_optional_query_param(self):
        async def handler(q: str | None = None) -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert plan.slots[0].owner == "query"

    def test_is_method_false_for_function(self):
        async def handler() -> dict:  # type: ignore[type-arg]
            return {}

        plan = build_plan(handler, "/")
        assert plan.is_method is False


# ---------------------------------------------------------------------------
# execute_plan tests (via ASGI)
# ---------------------------------------------------------------------------

class TestExecutePlan:
    """Use ASGI transport to exercise execute_plan end-to-end."""

    def _make_app(self, handler, route_path):  # type: ignore[no-untyped-def]
        from framework.resolution import execute_plan
        from framework.responses import finalize_response
        from starlette.applications import Starlette
        from starlette.routing import Route

        plan = build_plan(handler, route_path)

        async def endpoint(request: Request):  # type: ignore[return]
            result = await execute_plan(plan, request)
            return finalize_response(result, return_schema=plan.return_schema)

        return Starlette(routes=[Route(route_path, endpoint, methods=["GET", "POST"])])

    def test_path_param_coercion(self):
        async def handler(item_id: int) -> dict:  # type: ignore[type-arg]
            return {"id": item_id}

        app = self._make_app(handler, "/items/{item_id}")
        client = TestClient(app)
        resp = client.get("/items/42")
        assert resp.status_code == 200
        assert resp.json() == {"id": 42}

    def test_path_param_invalid_raises_validation_error(self):
        from framework.exceptions import FrameworkException
        from framework.exceptions.handlers import rest_exception_handler
        from framework.resolution import execute_plan
        from framework.responses import finalize_response
        from starlette.applications import Starlette
        from starlette.routing import Route

        async def handler(item_id: int) -> dict:  # type: ignore[type-arg]
            return {"id": item_id}

        plan = build_plan(handler, "/items/{item_id}")

        async def endpoint(request: Request):  # type: ignore[return]
            try:
                result = await execute_plan(plan, request)
                return finalize_response(result, return_schema=plan.return_schema)
            except FrameworkException as exc:
                return rest_exception_handler(exc)

        app = Starlette(routes=[Route("/items/{item_id}", endpoint, methods=["GET"])])
        client = TestClient(app)
        resp = client.get("/items/notanumber")
        assert resp.status_code == 422

    def test_query_param(self):
        async def handler(q: str = "default") -> dict:  # type: ignore[type-arg]
            return {"q": q}

        app = self._make_app(handler, "/search")
        client = TestClient(app)
        resp = client.get("/search?q=hello")
        assert resp.json() == {"q": "hello"}

    def test_query_param_default(self):
        async def handler(q: str = "default") -> dict:  # type: ignore[type-arg]
            return {"q": q}

        app = self._make_app(handler, "/search")
        client = TestClient(app)
        resp = client.get("/search")
        assert resp.json() == {"q": "default"}

    def test_body_param(self):
        class Payload(Schema):
            message: str

        async def handler(payload: Payload) -> dict:  # type: ignore[type-arg]
            return {"msg": payload.message}

        app = self._make_app(handler, "/echo")
        client = TestClient(app)
        resp = client.post("/echo", json={"message": "hello"})
        assert resp.json() == {"msg": "hello"}
