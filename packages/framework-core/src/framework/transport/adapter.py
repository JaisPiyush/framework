"""TransportAdapter Protocol — the integration seam between transports and the framework."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from framework.router.base import BaseRouter


@runtime_checkable
class TransportAdapter(Protocol):
    """Protocol that every transport adapter must satisfy.

    Adapters are responsible for:

    1. Tagging each incoming request scope with a ``TransportTag``.
    2. Mounting their routes onto the ASGI application during startup.
    """

    #: Human-readable adapter name (e.g. ``"rest"``).
    name: str

    #: Unique identifier for this adapter instance.  Must be unique across all
    #: registered adapters in a single process.
    transporter_id: str

    def mount(self, router: BaseRouter, app: Any) -> None:
        """Register routes from *router* onto *app*.

        Called once at startup after the ASGI app is created.
        *router* is the central ``Router`` instance.
        """
        ...

    def tag_request(self, scope: MutableMapping[str, Any]) -> None:
        """Attach a ``TransportTag`` to *scope* (mutates in place).

        Called once per request before the handler is dispatched.
        Sets ``scope["transport_tag"]``.
        """
        ...
