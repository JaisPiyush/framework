"""Per-request plan execution: fill parameter slots and call the handler."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from typing import Any, cast

import pydantic
from starlette.requests import Request

from framework.exceptions.http import ValidationError
from framework.resolution.plan import HandlerPlan, ParamSlot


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

    raise RuntimeError(f"Unknown slot owner: {slot.owner!r}")  # pragma: no cover


async def _get_body(request: Request) -> bytes:
    """Read and cache the request body on ``scope['_body_cache']``."""
    scope = request.scope
    if "_body_cache" not in scope:
        scope["_body_cache"] = await request.body()
    cached: bytes = scope["_body_cache"]
    return cached


async def execute_plan(
    plan: HandlerPlan,
    request: Request,
    instance: Any = None,
) -> Any:
    """Execute *plan* for the given *request*, returning the raw handler result.

    Does not handle response serialisation — that is the REST adapter's job.
    Path variable coercion failures and body validation failures raise
    ``ValidationError``, which the REST adapter maps to a 422 response.
    """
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
