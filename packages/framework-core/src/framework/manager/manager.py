"""Manager: central orchestration layer for bootstrapping and running the framework."""

from __future__ import annotations

import importlib
import logging
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from starlette.applications import Starlette

from framework.apps.registry import app_registry
from framework.orm.init import close_tortoise, init_tortoise
from framework.settings import (
    configure_from_dict,
    configure_from_env,
    configure_from_module,
    settings,
)
from framework.transport.registry import AdapterRegistry

logger = logging.getLogger(__name__)


class Manager:
    """Singleton orchestrator that wires settings, apps, ORM, and transports together.

    Typical usage::

        manager.run(router=router, settings={"DEBUG": True, ...})
    """

    def __init__(self) -> None:
        """Initialise in an unconfigured, un-bootstrapped state."""
        self._router: Any = None
        self._settings: Any = None  # dict | str | None
        self._bootstrapped: bool = False
        self._adapter_registry: AdapterRegistry = AdapterRegistry()

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def configure(
        self,
        *,
        router: Any = None,
        settings_src: Any = None,
    ) -> None:
        """Store router and apply settings (if not already configured).

        *settings_src* may be:

        - ``None`` — fall back to ``configure_from_env()``.
        - a ``dict`` — passed to ``configure_from_dict()``.
        - a ``str`` — treated as a dotted module path, passed to ``configure_from_module()``.
        """
        if router is not None:
            self._router = router

        # Only configure settings once; the underlying LazySettings enforces this.
        if settings._wrapped is None:
            if settings_src is None:
                configure_from_env()
            elif isinstance(settings_src, dict):
                configure_from_dict(settings_src)
            elif isinstance(settings_src, str):
                configure_from_module(settings_src)
            else:
                configure_from_dict(dict(settings_src))

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def bootstrap(
        self,
        *,
        router: Any = None,
        settings_src: Any = None,
    ) -> None:
        """Bootstrap the framework: configure settings, populate apps, init ORM.

        Idempotent — subsequent calls are no-ops.
        """
        if self._bootstrapped:
            return

        self.configure(router=router, settings_src=settings_src)

        # Populate the app registry.
        installed_apps: list[str] = getattr(settings, "INSTALLED_APPS", [])
        app_registry.populate(installed_apps)

        # Configure logging.
        debug: bool = getattr(settings, "DEBUG", False)
        logging.basicConfig(level=logging.DEBUG if debug else logging.WARNING)

        # Initialise ORM.
        await init_tortoise(settings)

        # Optional schema generation (for development/examples; Aerich handles
        # production migrations starting in Phase 6).
        if getattr(settings, "GENERATE_SCHEMAS", False):
            from tortoise import Tortoise
            await Tortoise.generate_schemas()
            logger.debug("Tortoise schema generation completed.")

        self._bootstrapped = True
        logger.debug("Manager bootstrapped successfully.")

    async def shutdown(self) -> None:
        """Shut down the framework: close ORM connections."""
        await close_tortoise()
        self._bootstrapped = False
        logger.debug("Manager shut down.")

    # ------------------------------------------------------------------
    # ASGI app construction
    # ------------------------------------------------------------------

    def _build_asgi_app(self) -> Starlette:
        """Create a Starlette app and mount all configured transport adapters.

        Called during startup, after ``bootstrap()`` has configured settings.
        """
        app = Starlette(routes=[])

        transport_paths: list[str] = getattr(settings, "TRANSPORTS", [])
        for dotted_path in transport_paths:
            adapter = self._load_adapter(dotted_path)
            self._adapter_registry.register(adapter)
            if self._router is not None:
                adapter.mount(self._router, app)

        return app

    def _load_middleware_class(self, dotted_path: str) -> type[Any]:
        """Import a middleware class from its dotted class path."""
        from framework.exceptions.http import ImproperlyConfigured

        module_path, _, class_name = dotted_path.rpartition(".")
        if not module_path:
            raise ImproperlyConfigured(
                f"MIDDLEWARE entry '{dotted_path}' must be a dotted path to a class, "
                "e.g. 'framework.auth.middleware.AuthenticationMiddleware'."
            )
        try:
            mod = importlib.import_module(module_path)
        except ImportError as exc:
            raise ImproperlyConfigured(
                f"Could not import middleware module '{module_path}': {exc}"
            ) from exc
        cls: type[Any] | None = getattr(mod, class_name, None)
        if cls is None:
            raise ImproperlyConfigured(
                f"Module '{module_path}' has no attribute '{class_name}'."
            )
        return cls

    def _load_adapter(self, dotted_path: str) -> Any:
        """Import and instantiate a transport adapter from its dotted class path."""
        from framework.exceptions.http import ImproperlyConfigured

        module_path, _, class_name = dotted_path.rpartition(".")
        if not module_path:
            raise ImproperlyConfigured(
                f"TRANSPORTS entry '{dotted_path}' must be a dotted path to a class, "
                "e.g. 'framework.rest.RestAdapter'."
            )
        try:
            mod = importlib.import_module(module_path)
        except ImportError as exc:
            raise ImproperlyConfigured(
                f"Could not import transport module '{module_path}': {exc}"
            ) from exc
        cls = getattr(mod, class_name, None)
        if cls is None:
            raise ImproperlyConfigured(
                f"Module '{module_path}' has no attribute '{class_name}'."
            )
        return cls()

    # ------------------------------------------------------------------
    # Server entry points
    # ------------------------------------------------------------------

    def _load_root_router(self) -> Any:
        """Load the router from the ``ROOT_ROUTER`` setting, if set.

        Returns the router object or ``None`` if ``ROOT_ROUTER`` is not configured.
        """
        root_router_path: str | None = getattr(settings, "ROOT_ROUTER", None)
        if root_router_path is None:
            return None
        module_path, _, attr_name = root_router_path.rpartition(".")
        if not module_path:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"ROOT_ROUTER '{root_router_path}' must be a dotted path to a router "
                "object, e.g. 'myproject.urls.router'."
            )
        try:
            mod = importlib.import_module(module_path)
        except ImportError as exc:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"Could not import ROOT_ROUTER module '{module_path}': {exc}"
            ) from exc
        router = getattr(mod, attr_name, None)
        if router is None:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"Module '{module_path}' has no attribute '{attr_name}'."
            )
        return router

    def runserver(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8000,
        reload: bool = False,
        **kwargs: Any,
    ) -> None:
        """Build the ASGI app and start the uvicorn server.

        Uses the Starlette lifespan context manager for startup/shutdown hooks.
        If no router was provided explicitly, loads it from the ``ROOT_ROUTER``
        setting.
        """
        manager_ref = self

        @asynccontextmanager
        async def lifespan(app: Starlette) -> AsyncGenerator[None, None]:
            await manager_ref.bootstrap(
                router=manager_ref._router,
                settings_src=manager_ref._settings,
            )
            # Load ROOT_ROUTER if no explicit router was provided.
            effective_router = manager_ref._router
            if effective_router is None:
                effective_router = manager_ref._load_root_router()

            transport_paths: list[str] = getattr(settings, "TRANSPORTS", [])
            for dotted_path in transport_paths:
                adapter = manager_ref._load_adapter(dotted_path)
                if effective_router is not None:
                    adapter.mount(effective_router, app)

            # Apply MIDDLEWARE in reverse order so the first entry in the
            # settings list becomes the outermost (first to receive requests).
            # Starlette's add_middleware prepends to its internal list, and
            # build_middleware_stack reverses that list when wrapping — so we
            # call add_middleware in *reversed* settings order to get the
            # intended outermost-first evaluation order.
            middleware_paths: list[str] = getattr(settings, "MIDDLEWARE", [])
            for mw_path in reversed(middleware_paths):
                mw_cls = manager_ref._load_middleware_class(mw_path)
                app.add_middleware(mw_cls)  # type: ignore[arg-type]
                logger.debug("Manager: added middleware '%s'.", mw_path)

            yield
            await manager_ref.shutdown()

        app = Starlette(routes=[], lifespan=lifespan)
        uvicorn.run(app, host=host, port=port, reload=reload, **kwargs)

    def run(
        self,
        *,
        router: Any = None,
        settings: Any = None,
        argv: list[str] | None = None,
    ) -> None:
        """CLI-style entry point.

        Stores *router* and *settings*, then dispatches based on *argv*.
        With no arguments starts the dev server.  Other commands are not
        implemented in Phase 1 (arrive in Phase 6).
        """
        if router is not None:
            self._router = router
        if settings is not None:
            self._settings = settings

        effective_argv = sys.argv[1:] if argv is None else argv
        if not effective_argv:
            self.runserver()
            return

        command = effective_argv[0]
        if command == "runserver":
            self.runserver()
        else:
            raise NotImplementedError(
                f"Command '{command}' is not implemented in Phase 1. "
                "Additional management commands arrive in Phase 6."
            )


# Module-level singleton.
manager: Manager = Manager()
