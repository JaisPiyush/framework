"""Decorator-based routing system with central composition and deferred includes."""

from __future__ import annotations

from typing import Any

from framework.exceptions.http import ImproperlyConfigured
from framework.router.base import BaseRouter, Mount, RouteRecord, _join, _normalize
from framework.router.include import Include, _PathEntry, include, path


class Router(BaseRouter):
    """Standard router for application use.

    Identical to ``ExtendedRouter`` in Phase 1; the distinction exists so that
    future phases can add subtree middleware and transport overrides only to
    ``ExtendedRouter`` without changing ``Router``'s surface.
    """

    def __init__(
        self,
        path: str = "",
        entries: list[Any] | None = None,
    ) -> None:
        """Initialise, optionally pre-loading *entries* produced by ``path()``."""
        super().__init__(path=path)
        self._entries: list[_PathEntry] = []
        if entries:
            for entry in entries:
                if not isinstance(entry, _PathEntry):
                    raise ImproperlyConfigured(
                        f"Router entries must be created with path(). Got {type(entry)!r}."
                    )
                self._entries.append(entry)

    def build(self) -> list[RouteRecord]:
        """Resolve all deferred includes, compose the full tree, and flatten to records.

        Called once at startup by the transport adapter.  Raises
        ``ImproperlyConfigured`` if any ``Include`` cannot be resolved.

        The ``path(prefix, target)`` helper mounts *target*'s routes under
        ``prefix + target._path``, preserving the target router's own prefix.
        """
        root = Router(path=self._path)
        root._routes = list(self._routes)
        root._children = list(self._children)

        for entry in self._entries:
            target = entry.target
            if isinstance(target, Include):
                target = target.resolve()

            effective_prefix = _normalize(entry.prefix)
            # Pre-combine: entry prefix + target's own path.
            # _flatten_with_override ignores the router's own _path, so we must
            # bake target._path into the mount path explicitly.
            combined = _join(effective_prefix, target._path)
            root._children.append(Mount(path=combined, router=target))

        return root._flatten()


class ExtendedRouter(BaseRouter):
    """Extended router reserved for future per-subtree middleware and transport overrides.

    Phase 1: identical behaviour to ``Router``.
    """

    def __init__(
        self,
        path: str = "",
        entries: list[Any] | None = None,
    ) -> None:
        """Initialise, optionally pre-loading *entries*."""
        super().__init__(path=path)
        self._entries: list[_PathEntry] = []
        if entries:
            for entry in entries:
                if not isinstance(entry, _PathEntry):
                    raise ImproperlyConfigured(
                        f"ExtendedRouter entries must be created with path(). "
                        f"Got {type(entry)!r}."
                    )
                self._entries.append(entry)

    def build(self) -> list[RouteRecord]:
        """Resolve includes and flatten — same as ``Router.build``."""
        root = ExtendedRouter(path=self._path)
        root._routes = list(self._routes)
        root._children = list(self._children)

        for entry in self._entries:
            target = entry.target
            if isinstance(target, Include):
                target = target.resolve()

            effective_prefix = _normalize(entry.prefix)
            combined = _join(effective_prefix, target._path)
            root._children.append(Mount(path=combined, router=target))

        return root._flatten()


__all__ = [
    "BaseRouter",
    "ExtendedRouter",
    "Include",
    "Mount",
    "RouteRecord",
    "Router",
    "include",
    "path",
]
