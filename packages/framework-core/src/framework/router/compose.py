"""Flatten/compose logic for converting a router tree into a flat list of RouteRecords."""

from __future__ import annotations

from framework.router.base import BaseRouter, RouteRecord


def flatten_router(router: BaseRouter) -> list[RouteRecord]:
    """Return all ``RouteRecord``s in *router*'s tree with fully-resolved paths.

    This is a thin wrapper around ``BaseRouter._flatten`` that provides a
    clean public surface for transport adapters.
    """
    return router._flatten()
