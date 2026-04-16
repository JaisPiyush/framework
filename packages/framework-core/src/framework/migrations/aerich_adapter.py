"""Programmatic Aerich integration.

Design
------
Aerich is treated as the migration engine, but the framework owns configuration
discovery so projects do not need ``aerich.ini``. The adapter derives a
Tortoise config from framework settings, computes the migrations directory for
project or single-file mode, and then drives ``aerich.Command`` directly.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from framework.exceptions.http import ImproperlyConfigured

if TYPE_CHECKING:
    from framework.manager import Manager


def _models_module(app: str) -> str | None:
    """Return the models module path for *app*, if one exists."""
    if app == "__main__":
        return "__main__"
    try:
        importlib.import_module(f"{app}.models")
    except ImportError:
        return None
    return f"{app}.models"


def _tortoise_config(manager: Manager) -> dict[str, Any]:
    """Build the Tortoise config dict Aerich expects."""
    from framework.settings import settings

    databases = getattr(settings, "DATABASES", {})
    installed_apps = getattr(settings, "INSTALLED_APPS", [])
    if "default" not in databases:
        raise ImproperlyConfigured("DATABASES must define a 'default' connection for migrations.")

    apps_config: dict[str, Any] = {}
    for app in installed_apps:
        module_path = _models_module(app)
        if module_path is None:
            continue
        label = "main" if app == "__main__" else app.rsplit(".", 1)[-1]
        apps_config[label] = {
            "models": [module_path, "aerich.models"],
            "default_connection": "default",
        }
    if not apps_config:
        apps_config["models"] = {
            "models": ["framework.orm._empty_models", "aerich.models"],
            "default_connection": "default",
        }
    connections = {
        alias: cfg["url"] if isinstance(cfg, dict) else cfg
        for alias, cfg in databases.items()
    }
    return {
        "connections": connections,
        "apps": apps_config,
    }


def _resolve_base_dir() -> Path:
    """Resolve the migrations base directory for project or single-file mode."""
    from framework.settings import settings

    base_dir = getattr(settings, "BASE_DIR", None)
    if base_dir is not None:
        return Path(base_dir)
    installed_apps = getattr(settings, "INSTALLED_APPS", [])
    if installed_apps == ["__main__"]:
        main_module = sys.modules.get("__main__")
        main_file = getattr(main_module, "__file__", None)
        if main_file is None:
            raise ImproperlyConfigured(
                "Cannot determine __main__.__file__ for single-file migrations."
            )
        return Path(main_file).resolve().parent
    root_router = getattr(settings, "ROOT_ROUTER", None)
    if not root_router:
        raise ImproperlyConfigured("Cannot derive BASE_DIR without BASE_DIR or ROOT_ROUTER.")
    module_path, _, _ = root_router.rpartition(".")
    module = importlib.import_module(module_path)
    module_file = getattr(module, "__file__", None)
    if module_file is None:
        raise ImproperlyConfigured(
            f"Cannot determine file location for ROOT_ROUTER module '{module_path}'."
        )
    return Path(module_file).resolve().parent.parent


def _migration_location() -> Path:
    """Return the migrations directory path."""
    return _resolve_base_dir() / "migrations"


async def _build_aerich_command(manager: Manager, *, app: str | None) -> tuple[Any, Path, bool]:
    """Instantiate and initialise an Aerich command object."""
    try:
        from aerich import Command  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImproperlyConfigured(
            "Aerich is not installed. Add 'aerich' to your dependencies."
        ) from exc

    location = _migration_location()
    location.mkdir(parents=True, exist_ok=True)
    tortoise_config = _tortoise_config(manager)
    app_name = app or next(iter(tortoise_config["apps"]))
    command = Command(tortoise_config=tortoise_config, app=app_name, location=str(location))
    initialised = False
    if not any(location.rglob("*.py")):
        await command.init()
        await command.init_db(safe=True)
        initialised = True
    return command, location, initialised


async def make_migrations(
    manager: Manager,
    *,
    app: str | None = None,
    name: str | None = None,
) -> list[Path]:
    """Generate new migration files and return their paths."""
    command, location, initialised = await _build_aerich_command(manager, app=app)
    before = {path.resolve() for path in location.rglob("*.py")}
    await command.migrate(name=name)
    after = {path.resolve() for path in location.rglob("*.py")}
    created = sorted(after if initialised else after - before)
    return created


async def migrate(manager: Manager, *, app: str | None = None, fake: bool = False) -> int:
    """Apply pending migrations and return the number applied."""
    command, _, _ = await _build_aerich_command(manager, app=app)
    result = await command.upgrade(fake=fake)
    if isinstance(result, list):
        return len(result)
    if isinstance(result, int):
        return result
    return 0
