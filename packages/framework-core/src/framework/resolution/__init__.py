"""Signature inspection and per-request execution: build plans at startup, execute at runtime."""

from __future__ import annotations

import inspect
import typing
from collections.abc import Callable
from typing import Any

import pydantic

from framework.resolution.classifiers import _extract_path_vars, classify_parameter
from framework.resolution.errors import HandlerConfigurationError
from framework.resolution.executor import execute_plan
from framework.resolution.plan import HandlerPlan, ParamSlot

__all__ = [
    "HandlerConfigurationError",
    "HandlerPlan",
    "ParamSlot",
    "build_plan",
    "execute_plan",
]


def _resolve_annotations(endpoint: Callable[..., Any]) -> dict[str, Any]:
    """Return resolved type annotations for *endpoint*, falling back gracefully.

    Uses ``typing.get_type_hints(include_extras=True)`` to:
    - Evaluate forward references and string annotations (from
      ``from __future__ import annotations``).
    - Preserve ``Annotated`` metadata (including ``Depends`` markers).
      Without ``include_extras=True``, ``Annotated[T, Depends(f)]`` would be
      silently stripped to ``T``, breaking dependency injection.

    Falls back to the raw ``__annotations__`` dict if resolution fails.
    """
    try:
        return typing.get_type_hints(endpoint, include_extras=True)
    except Exception:  # NameError for undefined forward references, etc.
        raw = getattr(endpoint, "__annotations__", {})
        return dict(raw)


def build_plan(endpoint: Callable[..., Any], route_path: str) -> HandlerPlan:
    """Inspect *endpoint* and return an immutable ``HandlerPlan``.

    Called exactly once per route at startup.  Never called at request time.

    Raises ``HandlerConfigurationError`` if any parameter cannot be classified.
    """
    sig = inspect.signature(endpoint)
    resolved_hints = _resolve_annotations(endpoint)
    path_vars = _extract_path_vars(route_path)
    handler_qualname = getattr(endpoint, "__qualname__", repr(endpoint))

    slots: list[ParamSlot] = []
    body_claimed = False
    is_method = False

    for param_name, param in sig.parameters.items():
        # Substitute the resolved annotation if the raw one is a string/forward-ref.
        resolved_ann = resolved_hints.get(param_name, param.annotation)
        if resolved_ann is not param.annotation:
            # Build a synthetic Parameter with the resolved annotation.
            param = param.replace(annotation=resolved_ann)

        slot, body_just_claimed = classify_parameter(
            param=param,
            route_path=route_path,
            path_vars=path_vars,
            handler_qualname=handler_qualname,
            body_claimed=body_claimed,
        )
        if slot.owner == "self":
            is_method = True
        if body_just_claimed:
            body_claimed = True
        slots.append(slot)

    # Determine return schema (use resolved hint for "return").
    return_annotation = resolved_hints.get("return", sig.return_annotation)
    return_schema: type[pydantic.BaseModel] | None = None
    if (
        return_annotation is not inspect.Parameter.empty
        and isinstance(return_annotation, type)
        and issubclass(return_annotation, pydantic.BaseModel)
    ):
        return_schema = return_annotation

    # Determine transport compatibility.
    has_request_slot = any(s.owner == "request" for s in slots)
    if has_request_slot:
        transports: frozenset[str] = frozenset({"rest"})
    else:
        transports = frozenset({"rest", "graphql", "grpc", "task"})

    return HandlerPlan(
        endpoint=endpoint,
        slots=tuple(slots),
        return_schema=return_schema,
        is_method=is_method,
        transports=transports,
    )
