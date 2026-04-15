"""Tortoise ORM initialisation and teardown helpers."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from tortoise import Tortoise

logger = logging.getLogger(__name__)

# Sentinel module path that registers no models but satisfies Tortoise's non-empty
# requirement when no app models are present.
_EMPTY_SENTINEL = "framework.orm._empty_models"


async def init_tortoise(settings: Any) -> None:
    """Initialise Tortoise ORM from framework *settings*.

    Reads ``settings.DATABASES`` and ``settings.INSTALLED_APPS``.  The
    ``"default"`` entry in ``DATABASES`` is required and its ``"url"`` key is
    passed through to Tortoise.

    Model discovery: for each app in ``INSTALLED_APPS``, attempts to import
    ``{app}.models``.  Apps that have no ``models`` module are silently skipped.
    For ``"__main__"`` the ``__main__`` module itself is used.

    Raises ``ImproperlyConfigured`` when ``DATABASES`` has no ``"default"``
    entry.
    """
    from framework.exceptions.http import ImproperlyConfigured

    databases: dict[str, Any] = getattr(settings, "DATABASES", {})
    if not databases or "default" not in databases:
        raise ImproperlyConfigured(
            "settings.DATABASES must have a 'default' entry with a 'url' key. "
            "Example: DATABASES = {'default': {'url': 'sqlite://:memory:'}}"
        )

    installed_apps: list[str] = getattr(settings, "INSTALLED_APPS", [])

    module_paths: list[str] = []
    for app_label in installed_apps:
        path = _discover_models_path(app_label)
        if path is not None:
            module_paths.append(path)

    # Tortoise requires a non-empty models list; use our empty sentinel if needed.
    if not module_paths:
        module_paths = [_EMPTY_SENTINEL]

    config: dict[str, Any] = {
        "connections": {
            alias: _build_connection(cfg)
            for alias, cfg in databases.items()
        },
        "apps": {
            "models": {
                "models": module_paths,
                "default_connection": "default",
            }
        },
    }

    await Tortoise.init(config=config)
    logger.debug("Tortoise ORM initialised with %d model module(s).", len(module_paths))


async def close_tortoise() -> None:
    """Close all Tortoise ORM database connections."""
    await Tortoise.close_connections()
    logger.debug("Tortoise ORM connections closed.")


def _build_connection(cfg: dict[str, Any] | str) -> str:
    """Extract the connection URL string from a database config entry."""
    if isinstance(cfg, str):
        return cfg
    if isinstance(cfg, dict) and "url" in cfg:
        url: str = cfg["url"]
        return url
    raise ValueError(
        f"Database config must be a URL string or a dict with a 'url' key, got: {cfg!r}"
    )


def _discover_models_path(app_label: str) -> str | None:
    """Return the dotted module path for ``{app_label}.models``, or ``None``."""
    if app_label == "__main__":
        # For single-file mode; use __main__ as the model module.
        return "__main__"
    module_path = f"{app_label}.models"
    try:
        importlib.import_module(module_path)
        return module_path
    except ImportError:
        return None
