"""HandlerPlan and ParamSlot frozen dataclasses."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ParamSlot:
    """Immutable description of a single handler parameter and how to fill it."""

    name: str
    """The parameter name as it appears in the function signature."""

    owner: str
    """One of: 'self', 'request', 'path', 'body', 'body_list', 'query', 'depends'."""

    annotation: Any
    """The type annotation (or ``inspect.Parameter.empty``)."""

    default: Any
    """The default value (or ``inspect.Parameter.empty`` if required)."""

    required: bool
    """True when there is no default value."""

    pydantic_model: Any = field(default=None)
    """Set for 'body' slots: the Pydantic model class used for validation."""

    coercer: Any = field(default=None)
    """Set for 'path' and 'query' slots: a callable that converts a string."""

    dependency: Any = field(default=None)
    """Set for 'depends' slots: the ``Depends`` instance to resolve."""


@dataclass(frozen=True)
class HandlerPlan:
    """Immutable description of a handler built once at startup via ``build_plan``."""

    endpoint: Callable[..., Any]
    """The original handler callable."""

    slots: tuple[ParamSlot, ...]
    """Ordered parameter descriptions, one per inspected parameter."""

    return_schema: type | None
    """Pydantic model to validate the return value through, or ``None``."""

    is_method: bool
    """True when the first parameter is named 'self'."""

    transports: frozenset[str]
    """Transport IDs this handler is compatible with."""
