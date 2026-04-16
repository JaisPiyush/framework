"""Per-request plan execution: fill parameter slots and call the handler.

Dependency injection lifecycle
------------------------------
When a handler (or a dependency callable) has ``"depends"`` slots,
``execute_plan`` owns the per-request DI lifecycle:

1. At the start of each top-level ``execute_plan`` call, two keys are
   initialised in ``request.scope`` (if absent):

   - ``_di_cache``   - ``dict[int, Any]``: caches resolved dependency values
     keyed by ``id(callable)``.  Shared across nested ``resolve_dependency``
     calls within a single request.
   - ``_di_cleanup`` - ``list[AsyncGenerator]``: async generators that have
     been advanced past their first yield.  Populated by ``resolve_dependency``
     for yield-based dependencies.

2. The handler is executed.

3. In a ``finally`` block, cleanup generators are awaited in **LIFO order**
   via ``aclose()``.  Each ``aclose()`` injects ``GeneratorExit`` at the
   yield point, running any ``finally`` blocks in the generator.  If a
   cleanup raises, the error is logged and the remaining generators are still
   cleaned up (no cleanup failure prevents others from running).
"""

from __future__ import annotations

import contextlib
import inspect
import json
import logging
from collections.abc import AsyncGenerator, Callable, MutableMapping
from typing import Any, cast

import pydantic
from starlette.requests import Request

from framework.exceptions.http import ValidationError
from framework.resolution.plan import HandlerPlan, ParamSlot

logger = logging.getLogger(__name__)


async def _fill_slot(slot: ParamSlot, request: Request, instance: Any) -> Any:
    """Resolve the value for a single ``ParamSlot`` from *request*."""
    if slot.owner == "self":
        return instance

    if slot.owner == "request":
        return request

    if slot.owner == "path":
        raw = request.path_params.get(slot.name)
        if raw is None:
            if not slot.required:
                return slot.default
            raise ValidationError(
                f"Missing path parameter '{slot.name}'.",
                details={"param": slot.name},
            )
        coercer: Callable[[str], Any] = cast(Callable[[str], Any], slot.coercer)
        try:
            return coercer(raw)
        except (ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid value for path parameter '{slot.name}': {raw!r}. "
                f"Expected {slot.annotation!r}.",
                details={"param": slot.name, "value": raw},
            ) from exc

    if slot.owner == "body":
        body_bytes = await _get_body(request)
        try:
            raw_data: Any = json.loads(body_bytes) if body_bytes else {}
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"Request body is not valid JSON: {exc}",
                details={"error": str(exc)},
            ) from exc
        try:
            model_cls: type[pydantic.BaseModel] = cast(
                type[pydantic.BaseModel], slot.pydantic_model
            )
            return model_cls.model_validate(raw_data)
        except pydantic.ValidationError as exc:
            raise ValidationError(
                "Request body validation failed.",
                details=exc.errors(),
            ) from exc

    if slot.owner == "body_list":
        body_bytes = await _get_body(request)
        try:
            raw_list: Any = json.loads(body_bytes) if body_bytes else []
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"Request body is not valid JSON: {exc}",
                details={"error": str(exc)},
            ) from exc
        if not isinstance(raw_list, list):
            raise ValidationError(
                "Request body must be a JSON array for list parameters.",
                details={"received_type": type(raw_list).__name__},
            )
        item_cls: type[pydantic.BaseModel] = cast(
            type[pydantic.BaseModel], slot.pydantic_model
        )
        try:
            return [item_cls.model_validate(item) for item in raw_list]
        except pydantic.ValidationError as exc:
            raise ValidationError(
                "Request body validation failed.",
                details=exc.errors(),
            ) from exc

    if slot.owner == "query":
        raw_val = request.query_params.get(slot.name)
        if raw_val is None:
            if not slot.required:
                return slot.default
            raise ValidationError(
                f"Missing required query parameter '{slot.name}'.",
                details={"param": slot.name},
            )
        coercer2: Callable[[str], Any] = cast(Callable[[str], Any], slot.coercer)
        try:
            return coercer2(raw_val)
        except (ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid value for query parameter '{slot.name}': {raw_val!r}. "
                f"Expected {slot.annotation!r}.",
                details={"param": slot.name, "value": raw_val},
            ) from exc

    if slot.owner == "depends":
        from framework.di.resolver import resolve_dependency
        dep = slot.dependency
        return await resolve_dependency(dep, request)

    raise RuntimeError(f"Unknown slot owner: {slot.owner!r}")  # pragma: no cover


async def _get_body(request: Request) -> bytes:
    """Read and cache the request body on ``scope['_body_cache']``."""
    scope = request.scope
    if "_body_cache" not in scope:
        scope["_body_cache"] = await request.body()
    cached: bytes = scope["_body_cache"]
    return cached


async def _run_cleanup(
    scope: MutableMapping[str, Any],
    handler_exc: BaseException | None = None,
) -> None:
    """Run all registered DI cleanup generators in LIFO order.

    Two cleanup strategies are used depending on whether the handler raised:

    - **Normal path** (``handler_exc is None``): ``await gen.__anext__()`` resumes
      the generator from after its ``yield`` statement.  Code written directly
      after ``yield`` (without a ``try/finally``) runs as expected.  The generator
      is expected to raise ``StopAsyncIteration`` after cleanup; if it yields again
      that is a bug in the dependency definition (logged and suppressed).
    - **Error path** (``handler_exc`` is set): ``await gen.aclose()`` injects
      ``GeneratorExit`` at the yield point so ``try/finally`` blocks still run,
      then the original exception propagates unchanged.

    If a cleanup step itself raises, the exception is logged and the remaining
    generators are still cleaned up (no single failure prevents others from running).
    """
    cleanup: list[AsyncGenerator[Any, None]] = scope.get("_di_cleanup", [])
    for gen in reversed(cleanup):
        try:
            if handler_exc is None:
                # Advance past the yield so code after ``yield`` executes.
                with contextlib.suppress(StopAsyncIteration):
                    await gen.__anext__()
                # If the generator yields a second time it's a bug; ignore it.
            else:
                # Let GeneratorExit trigger finally blocks in the generator.
                await gen.aclose()
        except StopAsyncIteration:
            pass  # harmless
        except Exception:
            logger.exception(
                "Exception in dependency cleanup generator %r; continuing.", gen
            )


async def execute_plan(
    plan: HandlerPlan,
    request: Request,
    instance: Any = None,
) -> Any:
    """Execute *plan* for the given *request*, returning the raw handler result.

    Initialises per-request DI state (cache + cleanup stack) in
    ``request.scope`` before calling the handler, and runs DI cleanup in a
    ``finally`` block after.

    Does not handle response serialisation — that is the REST adapter's job.
    Path variable coercion failures and body validation failures raise
    ``ValidationError``, which the REST adapter maps to a 422 response.
    """
    scope = request.scope
    # Initialise per-request DI state (idempotent; resolver may pre-populate).
    scope.setdefault("_di_cache", {})
    scope.setdefault("_di_cleanup", [])

    handler_exc: BaseException | None = None
    try:
        kwargs: dict[str, Any] = {}
        for slot in plan.slots:
            if slot.owner == "self":
                continue  # self is handled via instance directly
            kwargs[slot.name] = await _fill_slot(slot, request, instance)

        if plan.is_method:
            if instance is None:
                raise RuntimeError(
                    f"execute_plan: handler '{plan.endpoint.__qualname__}' is a method "
                    "but no 'instance' was provided."
                )
            result: Any = plan.endpoint(instance, **kwargs)
        else:
            result = plan.endpoint(**kwargs)

        if inspect.isawaitable(result):
            return await result
        return result
    except BaseException as exc:
        handler_exc = exc
        raise
    finally:
        await _run_cleanup(scope, handler_exc=handler_exc)
