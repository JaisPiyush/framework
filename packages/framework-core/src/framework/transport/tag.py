"""TransportTag frozen dataclass — attached to every request scope."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

# Allowed first-class transport types.
TransportType = Literal["rest", "graphql", "grpc", "websocket", "task", "custom"]


@dataclass(frozen=True)
class TransportTag:
    """Immutable tag attached to an ASGI scope identifying how a request arrived.

    *transport* is one of the ``TransportType`` literals.
    *transporter* is the unique ID of the adapter instance that tagged the request.
    *metadata* is a plain dict of adapter-specific context.

    .. warning::
        Although Python cannot enforce dict immutability, *metadata* must not
        be mutated after construction.  Treat it as read-only.
    """

    transport: TransportType
    transporter: str
    metadata: dict[str, str] = field(default_factory=dict)
