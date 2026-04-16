"""Parameter classification logic: maps inspect.Parameter → ParamSlot owner."""

from __future__ import annotations

import inspect
import re
import uuid
from collections.abc import Callable
from typing import Annotated, Any, Union, get_args, get_origin

import pydantic
from starlette.requests import Request

from framework.di.depends import Depends
from framework.resolution.errors import HandlerConfigurationError
from framework.resolution.plan import ParamSlot

# Primitives supported for path and query coercion.
_PRIMITIVE_TYPES: tuple[type, ...] = (int, str, float, bool, uuid.UUID)

# Regex to extract path variable names from a route path string, e.g. /items/{item_id}.
_PATH_VAR_RE = re.compile(r"\{(\w+)\}")


def _extract_path_vars(route_path: str) -> frozenset[str]:
    """Return the set of variable names embedded in *route_path*."""
    return frozenset(_PATH_VAR_RE.findall(route_path))


def _unwrap_optional(annotation: Any) -> tuple[bool, Any]:
    """Return ``(is_optional, inner_type)`` for ``Optional[T]`` / ``T | None``."""
    origin = get_origin(annotation)
    if origin is Union:
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            return True, args[0]
    return False, annotation


def _is_primitive(annotation: Any) -> bool:
    """Return True if *annotation* is a supported primitive (optionally wrapped in Optional)."""
    _, inner = _unwrap_optional(annotation)
    return inner in _PRIMITIVE_TYPES


def _coercer_for(annotation: Any) -> Callable[[str], Any]:
    """Return a coercion callable for a primitive annotation."""
    _, inner = _unwrap_optional(annotation)
    if inner is bool:
        def coerce_bool(v: str) -> bool:
            """Coerce a string to bool."""
            return v.lower() not in ("0", "false", "no", "")
        return coerce_bool
    if inner is uuid.UUID:
        coerce_uuid: Callable[[str], Any] = uuid.UUID
        return coerce_uuid
    coerce_prim: Callable[[str], Any] = inner  # int, str, float are already callables
    return coerce_prim


def _extract_list_pydantic_model(annotation: Any) -> type[pydantic.BaseModel] | None:
    """Return the item model if *annotation* is ``list[SomePydanticModel]``, else ``None``.

    Supports both ``list[T]`` and ``List[T]`` (typing.List) forms.
    """
    origin = get_origin(annotation)
    if origin is not list:
        return None
    args = get_args(annotation)
    if not args:
        return None
    item = args[0]
    if isinstance(item, type) and issubclass(item, pydantic.BaseModel):
        return item
    return None


def classify_parameter(
    param: inspect.Parameter,
    route_path: str,
    path_vars: frozenset[str],
    handler_qualname: str,
    body_claimed: bool,
) -> tuple[ParamSlot, bool]:
    """Classify a single parameter and return ``(ParamSlot, body_was_just_claimed)``.

    Classification is in strict priority order:

    1. ``self`` → owner ``"self"``
    2. Annotation is ``starlette.requests.Request`` → owner ``"request"``
    3. Name appears in path variables → owner ``"path"``
    4. Annotation is a Pydantic BaseModel subclass → owner ``"body"``
    5. Annotation is a supported primitive (or Optional[primitive]) → owner ``"query"``
    6. Unresolvable → raises ``HandlerConfigurationError``

    Returns a boolean indicating whether the body slot was just claimed (so the
    caller can track that only one body parameter is allowed per handler).
    """
    name = param.name
    annotation = param.annotation
    default = param.default
    required = default is inspect.Parameter.empty

    # Priority 0: Depends — checked before everything else.
    #
    # Two detection forms:
    #   a) Annotated[T, Depends(provider)]  — Depends in annotation metadata
    #   b) param: T = Depends(provider)     — Depends as the default value
    #
    dep: Depends | None = None

    if get_origin(annotation) is Annotated:
        ann_args = get_args(annotation)
        meta_deps = [m for m in ann_args[1:] if isinstance(m, Depends)]
        if len(meta_deps) > 1:
            raise HandlerConfigurationError(
                f"Handler '{handler_qualname}': parameter '{name}' has multiple "
                "Depends() markers in its Annotated type.  Only one is allowed."
            )
        if meta_deps:
            dep = meta_deps[0]
            # The real type annotation is the first arg of Annotated.
            annotation = ann_args[0]

    if dep is None and isinstance(default, Depends):
        dep = default

    if dep is not None:
        return (
            ParamSlot(
                name=name,
                owner="depends",
                annotation=annotation,
                default=default,
                required=False,  # dependencies are never "missing"
                dependency=dep,
            ),
            False,
        )

    # Priority 1: self
    if name == "self":
        return (
            ParamSlot(
                name=name,
                owner="self",
                annotation=annotation,
                default=default,
                required=False,
            ),
            False,
        )

    # Priority 2: Request annotation
    if annotation is Request:
        return (
            ParamSlot(name=name, owner="request", annotation=annotation,
                      default=default, required=False),
            False,
        )

    # Priority 3: path variable
    if name in path_vars:
        if annotation is inspect.Parameter.empty:
            ann: Any = str
        else:
            ann = annotation
        if not _is_primitive(ann):
            raise HandlerConfigurationError(
                f"Handler '{handler_qualname}': path parameter '{name}' has "
                f"unsupported annotation {ann!r}. "
                "Path parameters must be int, str, float, bool, UUID, or Optional[these]."
            )
        return (
            ParamSlot(
                name=name,
                owner="path",
                annotation=ann,
                default=default,
                required=required,
                coercer=_coercer_for(ann),
            ),
            False,
        )

    # Priority 4a: list[PydanticModel] body
    list_item_model = _extract_list_pydantic_model(annotation)
    if list_item_model is not None:
        if body_claimed:
            raise HandlerConfigurationError(
                f"Handler '{handler_qualname}': multiple body parameters detected. "
                "Only one Pydantic model parameter is allowed per handler."
            )
        return (
            ParamSlot(
                name=name,
                owner="body_list",
                annotation=annotation,
                default=default,
                required=required,
                pydantic_model=list_item_model,
            ),
            True,
        )

    # Priority 4b: Pydantic body (single model)
    if (
        isinstance(annotation, type)
        and issubclass(annotation, pydantic.BaseModel)
    ):
        if body_claimed:
            raise HandlerConfigurationError(
                f"Handler '{handler_qualname}': multiple body parameters detected. "
                "Only one Pydantic model parameter is allowed per handler."
            )
        return (
            ParamSlot(
                name=name,
                owner="body",
                annotation=annotation,
                default=default,
                required=required,
                pydantic_model=annotation,
            ),
            True,
        )

    # Priority 5: primitive → query
    if annotation is not inspect.Parameter.empty and _is_primitive(annotation):
        return (
            ParamSlot(
                name=name,
                owner="query",
                annotation=annotation,
                default=default,
                required=required,
                coercer=_coercer_for(annotation),
            ),
            False,
        )

    # Priority 6: unresolvable
    fixes = [
        f"  • Annotate '{name}' as Request to receive the raw Starlette request.",
        f"  • Annotate '{name}' as a Pydantic BaseModel subclass to parse from the body.",
        f"  • Annotate '{name}' as int, str, float, bool, or UUID to read from query string.",
        f"  • Add '{name}' as a path variable in your route path (e.g. '/route/{{{name}}}').",
        f"  • Use Annotated[T, Depends(provider)] or '{name} = Depends(provider)'"
        " to inject a dependency.",
    ]
    raise HandlerConfigurationError(
        f"Handler '{handler_qualname}': cannot classify parameter '{name}' "
        f"(annotation: {annotation!r}).\n"
        "Possible fixes:\n" + "\n".join(fixes)
    )
