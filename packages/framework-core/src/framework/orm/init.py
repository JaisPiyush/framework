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

    # Discover models per app and build per-app Tortoise namespaces so that
    # cross-app ForeignKey references (e.g. "accounts.User") resolve correctly.
    from framework.apps._file_entry import module_from_file, parse_file_entry

    app_modules: dict[str, list[str]] = {}
    for app_label_raw in installed_apps:
        file_entry = parse_file_entry(app_label_raw)
        if file_entry is not None:
            # File-path entry: "/path/to/main.py:APP_CONFIG"
            filepath, attr = file_entry
            module = module_from_file(filepath)
            if module is None:
                continue
            app_config_dict = getattr(module, attr, None)
            if not isinstance(app_config_dict, dict):
                continue
            models: list[str] = app_config_dict.get("models", [])
            tortoise_app = filepath.stem
            for model_path in models:
                app_modules.setdefault(tortoise_app, []).append(model_path)
        else:
            module_path = _discover_models_path(app_label_raw)
            if module_path is not None:
                # Use the last component of the dotted path as the Tortoise app name
                # (e.g. "apps.accounts" → "accounts").
                tortoise_app = app_label_raw.rsplit(".", 1)[-1]
                app_modules.setdefault(tortoise_app, []).append(module_path)

    # Build per-app Tortoise configuration.  Each installed app gets its own
    # namespace, enabling cross-app ForeignKey resolution.
    apps_config: dict[str, Any] = {}
    for tortoise_app, modules in app_modules.items():
        apps_config[tortoise_app] = {
            "models": modules,
            "default_connection": "default",
        }

    # Tortoise requires at least one app; use our empty sentinel if needed.
    if not apps_config:
        apps_config["models"] = {
            "models": [_EMPTY_SENTINEL],
            "default_connection": "default",
        }

    config: dict[str, Any] = {
        "connections": {
            alias: _build_connection(cfg)
            for alias, cfg in databases.items()
        },
        "apps": apps_config,
    }

    await Tortoise.init(config=config, _enable_global_fallback=True)
    logger.debug(
        "Tortoise ORM initialised with %d app(s) (%d module(s)).",
        len(apps_config),
        sum(len(m) for m in app_modules.values()),
    )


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
