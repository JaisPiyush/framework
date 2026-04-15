"""include() deferred router reference and path() helper for central router construction."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any

from framework.exceptions.http import ImproperlyConfigured


@dataclass
class Include:
    """Deferred reference to a router defined in another module.

    ``resolve()`` is called at ``Router.build()`` time, not at declaration time.
    """

    dotted_path: str

    def resolve(self) -> Any:
        """Import and return the router at ``dotted_path``.

        The path must point to a ``BaseRouter`` instance.  Raises
        ``ImproperlyConfigured`` with a clear message if the import fails or the
        attribute is not a router.
        """
        from framework.router.base import BaseRouter  # local import to avoid cycles

        module_path, _, attr = self.dotted_path.rpartition(".")
        if not module_path:
            raise ImproperlyConfigured(
                f"include('{self.dotted_path}'): path must be 'module.attribute', "
                "not a bare name."
            )
        try:
            mod = importlib.import_module(module_path)
        except ImportError as exc:
            raise ImproperlyConfigured(
                f"include('{self.dotted_path}'): could not import module "
                f"'{module_path}': {exc}"
            ) from exc
        router = getattr(mod, attr, None)
        if router is None:
            raise ImproperlyConfigured(
                f"include('{self.dotted_path}'): module '{module_path}' has no "
                f"attribute '{attr}'. Check the dotted path."
            )
        if not isinstance(router, BaseRouter):
            raise ImproperlyConfigured(
                f"include('{self.dotted_path}'): '{attr}' on '{module_path}' is "
                f"{type(router).__name__!r}, expected a BaseRouter instance."
            )
        return router


@dataclass
class _PathEntry:
    """Internal container produced by ``path()``.  Consumed by the central Router."""

    prefix: str
    target: Any  # BaseRouter | Include
    name: str | None = None


def include(dotted_path: str) -> Include:
    """Return a deferred reference to the router at *dotted_path*.

    Resolution is deferred until ``Router.build()`` is called.  Raises
    ``ImproperlyConfigured`` at build time if the path cannot be resolved.

    Example::

        path("/api/v1", include("myapp.routers.api_router"))
    """
    return Include(dotted_path=dotted_path)


def path(prefix: str, target: Any, *, name: str | None = None) -> _PathEntry:
    """Create a path entry for use with the central ``Router``.

    *target* is either a ``BaseRouter`` instance or an ``Include``.

    Example::

        Router(entries=[
            path("/api", include("myapp.api.router")),
            path("/health", health_router),
        ])
    """
    return _PathEntry(prefix=prefix, target=target, name=name)
