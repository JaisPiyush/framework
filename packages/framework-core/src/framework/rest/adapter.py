"""RestAdapter: mounts function handlers onto a Starlette app via the TransportAdapter protocol."""

from __future__ import annotations

import logging
from collections.abc import MutableMapping
from typing import Any

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from framework.exceptions.base import FrameworkException
from framework.exceptions.handlers import rest_exception_handler
from framework.resolution import build_plan, execute_plan
from framework.responses.finalize import finalize_response
from framework.router.base import BaseRouter, RouteRecord
from framework.transport.tag import TransportTag

logger = logging.getLogger(__name__)


class RestAdapter:
    """Transport adapter that wires function handlers onto a Starlette ASGI app.

    Satisfies the ``TransportAdapter`` protocol.  One instance per deployment;
    ``transporter_id`` must be unique across all adapters registered in a process.
    """

    name: str = "rest"

    def __init__(self, *, transporter_id: str = "rest:default") -> None:
        """Initialise with a unique *transporter_id*."""
        self.transporter_id: str = transporter_id

    def mount(self, router: BaseRouter, app: Any) -> None:
        """Build routes from *router* and attach them to *app*.

        *app* must be a Starlette application (or any object with a
        ``router.routes`` list).  Called once at startup.
        """
        records = router.build() if hasattr(router, "build") else router._flatten()

        starlette_routes: list[Route] = []
        for record in records:
            route = self._make_route(record)
            starlette_routes.append(route)

        # Append to the Starlette app's route list.
        app.router.routes.extend(starlette_routes)
        logger.debug(
            "RestAdapter '%s': mounted %d route(s).", self.transporter_id, len(starlette_routes)
        )

    def _make_route(self, record: RouteRecord) -> Route:
        """Build a Starlette ``Route`` from a ``RouteRecord``."""
        plan = build_plan(record.endpoint, record.path)
        adapter = self

        async def endpoint_handler(request: Request) -> Response:
            adapter.tag_request(request.scope)
            try:
                result = await execute_plan(plan, request)
                return finalize_response(result, return_schema=plan.return_schema)
            except FrameworkException as exc:
                return rest_exception_handler(exc)

        return Route(
            path=record.path,
            endpoint=endpoint_handler,
            methods=list(record.methods),
            name=record.name,
        )

    def tag_request(self, scope: MutableMapping[str, Any]) -> None:
        """Attach a ``TransportTag`` to *scope* in-place.

        Sets ``scope["transport_tag"]`` with REST-specific metadata.
        """
        scope["transport_tag"] = TransportTag(
            transport="rest",
            transporter=self.transporter_id,
            metadata={
                "method": scope.get("method", ""),
                "path": scope.get("path", ""),
            },
        )
