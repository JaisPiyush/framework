"""Transport tagging primitives: types, tags, adapter protocol, and registry."""

from __future__ import annotations

from typing import Any

from framework.transport.adapter import TransportAdapter
from framework.transport.registry import AdapterRegistry
from framework.transport.tag import TransportTag, TransportType

__all__ = [
    "AdapterRegistry",
    "TransportAdapter",
    "TransportTag",
    "TransportType",
    "get_transport_tag",
]


def get_transport_tag(request_or_scope: Any) -> TransportTag:
    """Extract the ``TransportTag`` from a request or ASGI scope.

    Accepts any of:

    - A Starlette ``Request`` (or any object with a ``.scope`` attribute).
    - A raw ASGI scope ``dict``.

    Raises ``RuntimeError`` if no tag is present on the scope.
    """
    if isinstance(request_or_scope, dict):
        scope = request_or_scope
    elif hasattr(request_or_scope, "scope"):
        scope = request_or_scope.scope
    else:
        raise RuntimeError(
            f"Cannot extract TransportTag from {type(request_or_scope).__name__!r}. "
            "Expected a Starlette Request, a dict scope, or an object with .scope."
        )

    tag = scope.get("transport_tag")
    if tag is None:
        raise RuntimeError(
            "No TransportTag found on scope. "
            "Ensure the TransportAdapter.tag_request() was called before handler dispatch."
        )
    if not isinstance(tag, TransportTag):
        raise RuntimeError(
            f"scope['transport_tag'] is {type(tag).__name__!r}, expected TransportTag."
        )
    return tag
