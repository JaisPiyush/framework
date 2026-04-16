"""Unit tests for the DI resolver and resolution integration.

Uses small in-memory fake providers to keep these tests independent of auth.

Note: this file intentionally does NOT use ``from __future__ import annotations``
because several tests define helper functions locally and embed them in
annotations.  String-ified annotations would prevent ``typing.get_type_hints``
from resolving local names, breaking the classification tests.
"""

from collections.abc import AsyncGenerator
from typing import Annotated, Any

import pytest
from framework.di.depends import Depends
from framework.di.resolver import resolve_dependency
from framework.resolution import build_plan, execute_plan
from starlette.requests import Request

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_scope(method: str = "GET", path: str = "/") -> dict[str, Any]:
    return {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": [],
        "path_params": {},
    }


def _make_request(**scope_overrides: Any) -> Request:
    scope = _make_scope(**scope_overrides)
    return Request(scope)


# ---------------------------------------------------------------------------
# Simple providers (module-level so get_type_hints can resolve them)
# ---------------------------------------------------------------------------

async def provide_int() -> int:
    return 99


async def provide_str() -> str:
    return "world"


def provide_sync() -> str:
    return "sync"


# Sub-dependency chain
async def _base_dep() -> str:
    return "base"


async def _derived_dep(b: Annotated[str, Depends(_base_dep)]) -> str:
    return f"derived({b})"


# Yield-based providers
async def _gen_dep_a() -> AsyncGenerator[str, None]:
    yield "A"


async def _gen_dep_b() -> AsyncGenerator[str, None]:
    yield "B"


# ---------------------------------------------------------------------------
# Tests: Depends marker classification
# ---------------------------------------------------------------------------

class TestDependsClassification:
    def test_annotated_form_classified_as_depends(self) -> None:
        async def handler(val: Annotated[int, Depends(provide_int)]) -> None:
            pass

        plan = build_plan(handler, "/")
        assert len(plan.slots) == 1
        slot = plan.slots[0]
        assert slot.owner == "depends"
        assert slot.dependency is not None
        assert slot.dependency.dependency is provide_int

    def test_default_value_form_classified_as_depends(self) -> None:
        async def handler(val: int = Depends(provide_int)) -> None:
            pass

        plan = build_plan(handler, "/")
        assert plan.slots[0].owner == "depends"

    def test_multiple_depends_in_annotated_raises(self) -> None:
        from framework.resolution.errors import HandlerConfigurationError

        async def handler(
            val: Annotated[int, Depends(provide_int), Depends(provide_int)]
        ) -> None:
            pass

        with pytest.raises(HandlerConfigurationError, match="multiple Depends"):
            build_plan(handler, "/")

    def test_depends_takes_priority_over_primitive(self) -> None:
        # Annotated[int, Depends(...)] — int would normally be query, but
        # the Depends metadata wins.
        async def handler(val: Annotated[int, Depends(provide_int)]) -> None:
            pass

        plan = build_plan(handler, "/")
        assert plan.slots[0].owner == "depends"


# ---------------------------------------------------------------------------
# Tests: resolve_dependency
# ---------------------------------------------------------------------------

class TestResolveDepency:
    @pytest.mark.anyio
    async def test_async_function(self) -> None:
        request = _make_request()
        dep = Depends(provide_int)
        result = await resolve_dependency(dep, request)
        assert result == 99

    @pytest.mark.anyio
    async def test_sync_function(self) -> None:
        request = _make_request()
        dep = Depends(provide_sync)
        result = await resolve_dependency(dep, request)
        assert result == "sync"

    @pytest.mark.anyio
    async def test_caching_same_callable(self) -> None:
        call_count = 0

        async def counted() -> int:
            nonlocal call_count
            call_count += 1
            return call_count

        request = _make_request()
        dep = Depends(counted)
        r1 = await resolve_dependency(dep, request)
        r2 = await resolve_dependency(dep, request)
        assert r1 == 1
        assert r2 == 1  # cached
        assert call_count == 1

    @pytest.mark.anyio
    async def test_no_cache(self) -> None:
        call_count = 0

        async def counted() -> int:
            nonlocal call_count
            call_count += 1
            return call_count

        request = _make_request()
        dep = Depends(counted, use_cache=False)
        r1 = await resolve_dependency(dep, request)
        r2 = await resolve_dependency(dep, request)
        assert r1 == 1
        assert r2 == 2
        assert call_count == 2

    @pytest.mark.anyio
    async def test_sub_dependency(self) -> None:
        request = _make_request()
        dep = Depends(_derived_dep)
        result = await resolve_dependency(dep, request)
        assert result == "derived(base)"

    @pytest.mark.anyio
    async def test_receives_request(self) -> None:
        async def wants_request(request: Request) -> str:
            return request.method

        request = _make_request(method="POST")
        dep = Depends(wants_request)
        result = await resolve_dependency(dep, request)
        assert result == "POST"

    @pytest.mark.anyio
    async def test_yield_based_dependency(self) -> None:
        log: list[str] = []

        async def gen_dep() -> AsyncGenerator[str, None]:
            log.append("setup")
            yield "value"
            log.append("teardown")

        request = _make_request()
        dep = Depends(gen_dep)
        value = await resolve_dependency(dep, request)
        assert value == "value"
        assert log == ["setup"]

        # cleanup stack should have the generator registered
        cleanup = request.scope.get("_di_cleanup", [])
        assert len(cleanup) == 1

    @pytest.mark.anyio
    async def test_yield_based_no_yield_raises(self) -> None:
        async def empty_gen() -> AsyncGenerator[None, None]:
            return
            yield  # unreachable, makes it a generator

        request = _make_request()
        dep = Depends(empty_gen)
        with pytest.raises(RuntimeError, match="yielded no value"):
            await resolve_dependency(dep, request)


# ---------------------------------------------------------------------------
# Module-level providers for execute_plan integration tests
# ---------------------------------------------------------------------------

async def _gen_with_log(log: list[str], label: str) -> AsyncGenerator[str, None]:
    log.append(f"setup-{label}")
    yield label
    log.append(f"teardown-{label}")


# ---------------------------------------------------------------------------
# Tests: execute_plan integration (cleanup lifecycle)
# ---------------------------------------------------------------------------

class TestExecutePlanWithDI:
    @pytest.mark.anyio
    async def test_basic_depends_in_handler(self) -> None:
        async def handler(val: Annotated[int, Depends(provide_int)]) -> dict[str, int]:
            return {"val": val}

        plan = build_plan(handler, "/")
        request = _make_request()
        result = await execute_plan(plan, request)
        assert result == {"val": 99}

    @pytest.mark.anyio
    async def test_cleanup_runs_after_handler(self) -> None:
        log: list[str] = []

        async def gen_dep() -> AsyncGenerator[str, None]:
            log.append("setup")
            yield "value"
            log.append("teardown")

        async def handler(v: Annotated[str, Depends(gen_dep)]) -> str:
            log.append(f"handler:{v}")
            return v

        plan = build_plan(handler, "/")
        request = _make_request()
        result = await execute_plan(plan, request)
        assert result == "value"
        assert log == ["setup", "handler:value", "teardown"]

    @pytest.mark.anyio
    async def test_cleanup_runs_even_on_handler_exception(self) -> None:
        log: list[str] = []

        async def gen_dep() -> AsyncGenerator[str, None]:
            log.append("setup")
            try:
                yield "value"
            finally:
                log.append("teardown")

        async def handler(v: Annotated[str, Depends(gen_dep)]) -> str:
            raise ValueError("handler error")

        plan = build_plan(handler, "/")
        request = _make_request()
        with pytest.raises(ValueError, match="handler error"):
            await execute_plan(plan, request)
        assert "teardown" in log

    @pytest.mark.anyio
    async def test_cleanup_lifo_order(self) -> None:
        log: list[str] = []

        async def dep_a() -> AsyncGenerator[str, None]:
            log.append("setup-A")
            yield "A"
            log.append("teardown-A")

        async def dep_b() -> AsyncGenerator[str, None]:
            log.append("setup-B")
            yield "B"
            log.append("teardown-B")

        async def handler(
            a: Annotated[str, Depends(dep_a)],
            b: Annotated[str, Depends(dep_b)],
        ) -> str:
            return a + b

        plan = build_plan(handler, "/")
        request = _make_request()
        await execute_plan(plan, request)
        # teardown must be LIFO: B was set up after A, so B tears down first
        assert log == ["setup-A", "setup-B", "teardown-B", "teardown-A"]

    @pytest.mark.anyio
    async def test_caching_within_single_request(self) -> None:
        call_count = 0

        async def counted() -> int:
            nonlocal call_count
            call_count += 1
            return call_count

        async def handler(
            a: Annotated[int, Depends(counted)],
            b: Annotated[int, Depends(counted)],
        ) -> dict[str, int]:
            return {"a": a, "b": b}

        plan = build_plan(handler, "/")
        request = _make_request()
        result = await execute_plan(plan, request)
        # Both slots use the same provider; it should only run once.
        assert result["a"] == result["b"] == 1
        assert call_count == 1

    @pytest.mark.anyio
    async def test_default_value_form_resolves(self) -> None:
        async def handler(val: int = Depends(provide_int)) -> int:
            return val

        plan = build_plan(handler, "/")
        request = _make_request()
        result = await execute_plan(plan, request)
        assert result == 99
