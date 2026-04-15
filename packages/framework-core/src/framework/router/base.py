"""BaseRouter, RouteRecord, and Mount — the core routing data structures."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


def _normalize(path: str) -> str:
    """Normalise a path segment: leading slash enforced, trailing slash stripped.

    Empty paths become ``""``.  A lone ``"/"`` becomes ``""``.
    """
    if not path or path == "/":
        return ""
    path = path.rstrip("/")
    if not path.startswith("/"):
        path = "/" + path
    return path


def _join(a: str, b: str) -> str:
    """Concatenate two normalised path segments into a single path.

    Both *a* and *b* must already be normalised (via ``_normalize``).
    """
    if not a:
        return b
    if not b:
        return a
    return a + b


@dataclass(frozen=True)
class RouteRecord:
    """Immutable record of a single route declaration."""

    path: str
    methods: tuple[str, ...]
    endpoint: Callable[..., Any]
    name: str | None


@dataclass(frozen=True)
class Mount:
    """Immutable record linking a path prefix to a child router."""

    path: str
    router: BaseRouter


class BaseRouter:
    """Decorator-based router with prefix-aware composition.

    Every ``BaseRouter`` has its own ``path`` prefix (default ``""``).
    Routes registered via decorators receive ``router.path + route_path``.
    Child routers are added via ``append``; the full tree is flattened by
    ``_flatten``.
    """

    def __init__(self, path: str = "") -> None:
        """Initialise with an optional path prefix."""
        self._path: str = _normalize(path)
        self._routes: list[RouteRecord] = []
        self._children: list[Mount] = []

    # ------------------------------------------------------------------
    # HTTP method decorators
    # ------------------------------------------------------------------

    def _route(
        self,
        path: str,
        methods: tuple[str, ...],
        *,
        name: str | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register *endpoint* under *path* for *methods*."""
        norm = _normalize(path)

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            record = RouteRecord(
                path=norm,
                methods=methods,
                endpoint=func,
                name=name,
            )
            self._routes.append(record)
            return func

        return decorator

    def get(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a GET route."""
        return self._route(path, ("GET",), name=name)

    def post(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a POST route."""
        return self._route(path, ("POST",), name=name)

    def put(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a PUT route."""
        return self._route(path, ("PUT",), name=name)

    def patch(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a PATCH route."""
        return self._route(path, ("PATCH",), name=name)

    def delete(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a DELETE route."""
        return self._route(path, ("DELETE",), name=name)

    def head(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register a HEAD route."""
        return self._route(path, ("HEAD",), name=name)

    def options(
        self, path: str, *, name: str | None = None
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register an OPTIONS route."""
        return self._route(path, ("OPTIONS",), name=name)

    # ------------------------------------------------------------------
    # Composition API
    # ------------------------------------------------------------------

    def append(self, child: BaseRouter, path: str | None = None) -> None:
        """Attach *child* as a sub-router, optionally overriding its prefix.

        If *path* is provided and differs from the child's own ``path``, the
        override wins and a ``RuntimeWarning`` is emitted the first time this
        happens in the process.
        """
        if path is not None:
            effective_path = _normalize(path)
            if effective_path != child._path and child._path != "":
                warnings.warn(
                    f"append() path override '{effective_path}' replaces child router's "
                    f"own path '{child._path}'. The override wins.",
                    RuntimeWarning,
                    stacklevel=2,
                )
        else:
            effective_path = child._path
        self._children.append(Mount(path=effective_path, router=child))

    @classmethod
    def compose(
        cls,
        *children: BaseRouter,
        path: str = "",
    ) -> BaseRouter:
        """Pure classmethod: create a new router containing all *children*.

        Does not mutate any of the inputs.
        """
        root = cls(path=path)
        for child in children:
            root.append(child)
        return root

    # ------------------------------------------------------------------
    # Flattening
    # ------------------------------------------------------------------

    def _flatten(self, parent_prefix: str = "") -> list[RouteRecord]:
        """Return all ``RouteRecord``s with fully-resolved absolute paths.

        Recurses into child routers, prepending accumulated prefixes.
        """
        my_prefix = _join(parent_prefix, self._path)
        result: list[RouteRecord] = []
        for record in self._routes:
            full_path = _join(my_prefix, record.path)
            if not full_path:
                full_path = "/"
            result.append(
                RouteRecord(
                    path=full_path,
                    methods=record.methods,
                    endpoint=record.endpoint,
                    name=record.name,
                )
            )
        for mount in self._children:
            child_prefix = _join(my_prefix, mount.path)
            # Temporarily redirect the child's own prefix to the mount point
            # by passing child_prefix as the parent for the child's own routes.
            # We bypass the child._path by passing the combined prefix directly.
            result.extend(mount.router._flatten_with_override(child_prefix))
        return result

    def _flatten_with_override(self, prefix: str) -> list[RouteRecord]:
        """Flatten this router's routes using *prefix* instead of self._path."""
        result: list[RouteRecord] = []
        for record in self._routes:
            full_path = _join(prefix, record.path)
            if not full_path:
                full_path = "/"
            result.append(
                RouteRecord(
                    path=full_path,
                    methods=record.methods,
                    endpoint=record.endpoint,
                    name=record.name,
                )
            )
        for mount in self._children:
            child_prefix = _join(prefix, mount.path)
            result.extend(mount.router._flatten_with_override(child_prefix))
        return result
