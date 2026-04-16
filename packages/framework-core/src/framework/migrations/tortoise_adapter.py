"""Native Tortoise ORM migrations integration."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from tortoise import Tortoise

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
    """Build the Tortoise config dict."""
    from framework.apps._file_entry import module_from_file, parse_file_entry
    from framework.settings import settings

    databases = getattr(settings, "DATABASES", {})
    installed_apps = getattr(settings, "INSTALLED_APPS", [])
    if "default" not in databases:
        raise ImproperlyConfigured("DATABASES must define a 'default' connection for migrations.")

    apps_config: dict[str, Any] = {}
    for app in installed_apps:
        file_entry = parse_file_entry(app)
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
            if not models:
                continue
            label = filepath.stem
            apps_config[label] = {
                "models": list(models),
                "default_connection": "default",
            }
        else:
            module_path = _models_module(app)
            if module_path is None:
                continue
            label = "main" if app == "__main__" else app.rsplit(".", 1)[-1]
            apps_config[label] = {
                "models": [module_path],
                "default_connection": "default",
            }
    if not apps_config:
        apps_config["models"] = {
            "models": ["framework.orm._empty_models"],
            "default_connection": "default",
        }

    # Add migrations module to each app config for autodetection
    for label, app_config in apps_config.items():
        app_config["migrations"] = f"migrations.{label}"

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
    from framework.apps._file_entry import parse_file_entry
    from framework.settings import settings

    base_dir = getattr(settings, "BASE_DIR", None)
    if base_dir is not None:
        return Path(base_dir)

    installed_apps = getattr(settings, "INSTALLED_APPS", [])

    # File-entry mode: derive BASE_DIR from the referenced file's directory.
    for app in installed_apps:
        file_entry = parse_file_entry(app)
        if file_entry is not None:
            filepath, _ = file_entry
            return filepath.parent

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


def _ensure_migrations_directory(labels: list[str] | None = None) -> None:
    """Ensure the base migrations directory exists and is a valid python package."""
    location = _resolve_base_dir() / "migrations"
    location.mkdir(parents=True, exist_ok=True)
    init_path = location / "__init__.py"
    if not init_path.exists():
        init_path.write_text("", encoding="utf-8")
        
    if labels:
        for label in labels:
            app_dir = location / label
            app_dir.mkdir(exist_ok=True)
            app_init = app_dir / "__init__.py"
            if not app_init.exists():
                app_init.write_text("", encoding="utf-8")
                
    importlib.invalidate_caches()
    # Ensure migrations base is part of path
    base_dir_str = str(_resolve_base_dir())
    if base_dir_str not in sys.path:
        sys.path.insert(0, base_dir_str)


async def make_migrations(
    manager: Manager,
    *,
    app: str | None = None,
    name: str | None = None,
) -> list[Path]:
    """Generate new migration files and return their paths."""
    from tortoise.migrations.autodetector import MigrationAutodetector

    config = _tortoise_config(manager)
    _ensure_migrations_directory(list(config["apps"].keys()))

    # Init tortoise without schemas, specifically using our config.
    try:
        await Tortoise.init(config=config)
        
        apps_dict = config["apps"]
        autodetector = MigrationAutodetector(Tortoise.apps, apps_dict)
        writers = await autodetector.changes()

        paths = []
        for writer in writers:
            if app and writer.app_label != app:
                continue
            if name:
                try:
                    number = int(writer.name.split("_", 1)[0])
                except ValueError:
                    number = 1
                writer.name = f"{number}_{name}"
            
            p = Path(writer.write())
            paths.append(p)
            
        return paths

    finally:
        await Tortoise.close_connections()


async def migrate(manager: Manager, *, app: str | None = None, fake: bool = False) -> int:
    """Apply pending migrations and return the number applied."""
    from tortoise.migrations.api import migrate as api_migrate
    from typing import Any
    import sys

    config = _tortoise_config(manager)
    _ensure_migrations_directory(list(config["apps"].keys()))
    
    count = 0

    def reporter(connection_name: str, plan: list[Any], fake: bool, dry_run: bool) -> None:
        if not plan:
            print("No migrations to apply.")
            return
        
        apps = sorted(list(set(step.migration.app_label for step in plan)))
        print("Operations to perform:")
        print(f"  Apply all migrations: {', '.join(apps)}")
        print("Running migrations:")

    def progress(event: str, app_label: str, name: str) -> None:
        nonlocal count
        if event == "apply_start":
            print(f"  Applying {app_label}.{name}... ", end="")
            sys.stdout.flush()
        elif event == "apply_done":
            print("OK")
            count += 1
            
    try:
        await api_migrate(
            config=config,
            app_labels=[app] if app else None,
            fake=fake,
            reporter=reporter,
            progress=progress,
        )
        return count
    finally:
        await Tortoise.close_connections()
