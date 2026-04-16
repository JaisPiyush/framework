"""Dependency resolution engine.

Design
------
``resolve_dependency`` is the per-request workhorse.  It is called from
``framework.resolution.executor._fill_slot`` whenever a slot has
``owner == "depends"``.

Per-request state
~~~~~~~~~~~~~~~~~
Two keys are stored on ``request.scope`` to persist DI state across nested
dependency calls within a single request:

- ``_di_cache``  (dict[int, Any]):  maps ``id(callable)`` → resolved value.
  Populated by dependencies where ``use_cache=True``.
- ``_di_cleanup`` (list[AsyncGenerator]): async generators that have been
  advanced past their first ``yield``.  Cleaned up LIFO after the handler
  returns (see ``execute_plan`` in the executor).

Yield-based dependencies
~~~~~~~~~~~~~~~~~~~~~~~~
An async generator dependency yields exactly once.  The yielded value is
the dependency value.  After the request handler returns (or raises),
``execute_plan`` calls ``aclose()`` on each generator in reverse registration
order.  ``aclose()`` injects ``GeneratorExit`` at the yield point, which runs
any ``finally`` cleanup in the generator body.

Sub-dependencies
~~~~~~~~~~~~~~~~
``resolve_dependency`` builds a ``HandlerPlan`` for the dependency callable
using the same ``build_plan`` machinery as top-level handlers.  This means
sub-dependencies can themselves declare ``Depends`` parameters and will be
resolved recursively.
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import AsyncGenerator
from typing import Any

from starlette.requests import Request

from framework.di.depends import Depends

logger = logging.getLogger(__name__)


async def resolve_dependency(
    depends: Depends,
    request: Request,
) -> Any:
    """Resolve a single ``Depends`` marker for the current *request*.

    Handles caching, sub-dependency resolution, sync/async callables, and
    async generator (yield-based) dependencies.

    Args:
        depends: The ``Depends`` marker describing which callable to invoke.
        request: The Starlette request, used to access per-request cache and
            cleanup stacks stored in ``request.scope``.

    Returns:
        The resolved dependency value — either the return value of the
        callable or the value yielded by an async generator.
    """
    # Lazy-import here avoids a circular import at module-load time:
    # resolver → resolution → classifiers → di.depends (OK)
    # resolver → resolution → __init__ (which imports classifiers, OK)
    from framework.resolution import build_plan
    from framework.resolution.executor import _fill_slot

    scope = request.scope
    cache: dict[int, Any] = scope.setdefault("_di_cache", {})
    cleanup: list[AsyncGenerator[Any, None]] = scope.setdefault("_di_cleanup", [])

    callable_id = id(depends.dependency)
    if depends.use_cache and callable_id in cache:
        return cache[callable_id]

    # Build (or reuse cached) plan for the dependency callable.
    # The route path is "" — dependencies don't have path variables.
    plan = build_plan(depends.dependency, "")

    # Resolve each parameter slot for the dependency callable.
    dep_kwargs: dict[str, Any] = {}
    for slot in plan.slots:
        if slot.owner == "self":
            continue
        if slot.owner == "depends":
            dep = slot.dependency
            dep_kwargs[slot.name] = await resolve_dependency(dep, request)
        else:
            dep_kwargs[slot.name] = await _fill_slot(slot, request, None)

    # Invoke the callable.
    raw = depends.dependency(**dep_kwargs)

    if inspect.isasyncgen(raw):
        # Yield-based: advance to the first yield to get the value.
        gen: AsyncGenerator[Any, None] = raw
        try:
            value: Any = await gen.__anext__()
        except StopAsyncIteration as exc:
            raise RuntimeError(
                f"Dependency {depends.dependency!r} is an async generator that "
                "yielded no value. Yield exactly once."
            ) from exc
        cleanup.append(gen)
    elif inspect.iscoroutine(raw) or inspect.isawaitable(raw):
        value = await raw
    else:
        value = raw

    if depends.use_cache:
        cache[callable_id] = value

    return value
