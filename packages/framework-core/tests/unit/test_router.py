"""Tests for framework.router."""

import warnings

import pytest
from framework.exceptions import ImproperlyConfigured
from framework.router import ExtendedRouter, Mount, Router, RouteRecord, include, path
from framework.router.base import BaseRouter, _join, _normalize

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

class TestNormalize:
    def test_empty_string(self):
        assert _normalize("") == ""

    def test_just_slash(self):
        assert _normalize("/") == ""

    def test_strips_trailing(self):
        assert _normalize("/foo/") == "/foo"

    def test_adds_leading(self):
        assert _normalize("foo") == "/foo"

    def test_deep_path(self):
        assert _normalize("a/b/c/") == "/a/b/c"


class TestJoin:
    def test_both_empty(self):
        assert _join("", "") == ""

    def test_a_empty(self):
        assert _join("", "/foo") == "/foo"

    def test_b_empty(self):
        assert _join("/foo", "") == "/foo"

    def test_concatenation(self):
        assert _join("/api", "/users") == "/api/users"


# ---------------------------------------------------------------------------
# BaseRouter
# ---------------------------------------------------------------------------

class TestBaseRouterDecorators:
    def test_get_decorator(self):
        r = BaseRouter()

        @r.get("/hello")
        async def hello():  # type: ignore[return]
            pass

        records = r._flatten()
        assert len(records) == 1
        assert records[0].path == "/hello"
        assert records[0].methods == ("GET",)
        assert records[0].endpoint is hello

    def test_post_decorator(self):
        r = BaseRouter()

        @r.post("/submit")
        async def submit():  # type: ignore[return]
            pass

        records = r._flatten()
        assert records[0].methods == ("POST",)

    def test_all_methods(self):
        r = BaseRouter()
        for method_name in ("get", "post", "put", "patch", "delete", "head", "options"):
            decorator = getattr(r, method_name)

            @decorator(f"/{method_name}")
            async def handler():  # type: ignore[return]
                pass

        assert len(r._flatten()) == 7

    def test_named_route(self):
        r = BaseRouter()

        @r.get("/x", name="my-route")
        async def x():  # type: ignore[return]
            pass

        assert r._flatten()[0].name == "my-route"

    def test_prefix_prepended(self):
        r = BaseRouter(path="/api")

        @r.get("/users")
        async def users():  # type: ignore[return]
            pass

        assert r._flatten()[0].path == "/api/users"


class TestBaseRouterAppend:
    def test_append_child(self):
        parent = BaseRouter(path="/api")
        child = BaseRouter(path="/v1")

        @child.get("/items")
        async def items():  # type: ignore[return]
            pass

        parent.append(child)
        records = parent._flatten()
        assert records[0].path == "/api/v1/items"

    def test_append_with_path_override(self):
        parent = BaseRouter()
        child = BaseRouter(path="/original")

        @child.get("/x")
        async def x():  # type: ignore[return]
            pass

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            parent.append(child, path="/override")
            assert len(w) == 1
            assert issubclass(w[0].category, RuntimeWarning)

        records = parent._flatten()
        assert records[0].path == "/override/x"

    def test_append_path_override_no_warning_when_child_empty(self):
        parent = BaseRouter()
        child = BaseRouter()  # no own path

        @child.get("/x")
        async def x():  # type: ignore[return]
            pass

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            parent.append(child, path="/prefix")
        assert len(w) == 0
        records = parent._flatten()
        assert records[0].path == "/prefix/x"


class TestBaseRouterCompose:
    def test_compose_is_pure(self):
        r1 = BaseRouter()

        @r1.get("/a")
        async def a():  # type: ignore[return]
            pass

        r2 = BaseRouter()

        @r2.get("/b")
        async def b():  # type: ignore[return]
            pass

        composed = BaseRouter.compose(r1, r2)
        # Originals are unmodified
        assert len(r1._flatten()) == 1
        assert len(r2._flatten()) == 1
        # Composed has both
        assert len(composed._flatten()) == 2

    def test_compose_with_path(self):
        r = BaseRouter()

        @r.get("/x")
        async def x():  # type: ignore[return]
            pass

        composed = BaseRouter.compose(r, path="/prefix")
        records = composed._flatten()
        assert records[0].path == "/prefix/x"


# ---------------------------------------------------------------------------
# Router.build with Include
# ---------------------------------------------------------------------------

class TestRouterBuild:
    def test_build_simple_router(self):
        r = Router()

        @r.get("/hello")
        async def hello():  # type: ignore[return]
            pass

        records = r.build()
        assert len(records) == 1
        assert records[0].path == "/hello"

    def test_build_with_path_entries(self):
        child = Router(path="/v1")

        @child.get("/items")
        async def items():  # type: ignore[return]
            pass

        root = Router(entries=[path("/api", child)])
        records = root.build()
        assert len(records) == 1
        # entry prefix "/api" + child path "/v1" + route "/items" = "/api/v1/items"
        assert records[0].path == "/api/v1/items"

    def test_include_fails_gracefully(self):
        root = Router(entries=[path("/bad", include("nonexistent.module.router"))])
        with pytest.raises(ImproperlyConfigured, match=r"nonexistent\.module"):
            root.build()

    def test_extended_router_build(self):
        r = ExtendedRouter()

        @r.get("/z")
        async def z():  # type: ignore[return]
            pass

        records = r.build()
        assert records[0].path == "/z"


# ---------------------------------------------------------------------------
# RouteRecord and Mount are frozen
# ---------------------------------------------------------------------------

class TestFrozenDataclasses:
    def test_route_record_frozen(self):
        async def h():  # type: ignore[return]
            pass

        record = RouteRecord(path="/x", methods=("GET",), endpoint=h, name=None)
        with pytest.raises((AttributeError, TypeError)):
            record.path = "/y"  # type: ignore[misc]

    def test_mount_frozen(self):
        r = BaseRouter()
        mount = Mount(path="/x", router=r)
        with pytest.raises((AttributeError, TypeError)):
            mount.path = "/y"  # type: ignore[misc]
