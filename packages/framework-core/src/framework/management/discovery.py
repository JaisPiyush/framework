"""Command discovery helpers for apps and settings."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, cast

from framework.exceptions.http import ImproperlyConfigured
from framework.management.base import BaseCommand


def _import_command_class(import_path: str) -> type[BaseCommand]:
    """Resolve *import_path* to a ``BaseCommand`` subclass."""
    module_path, _, class_name = import_path.rpartition(".")
    if not module_path:
        raise ImproperlyConfigured(f"Invalid command import path '{import_path}'.")
    module = importlib.import_module(module_path)
    cmd_class = getattr(module, class_name, None)
    if (
        cmd_class is None
        or not isinstance(cmd_class, type)
        or not issubclass(cmd_class, BaseCommand)
    ):
        raise ImproperlyConfigured(
            f"'{import_path}' does not resolve to a BaseCommand subclass."
        )
    return cast(type[BaseCommand], cmd_class)


def discover_app_commands(installed_apps: list[str]) -> list[tuple[str, str]]:
    """Return lazily loadable commands found in app ``management/commands`` packages."""
    from framework.apps._file_entry import parse_file_entry

    discovered: list[tuple[str, str]] = []
    for app in installed_apps:
        if app == "__main__":
            continue
        if parse_file_entry(app) is not None:
            # Single-file entries don't have a management/commands package structure.
            continue
        module = importlib.import_module(app)
        package_paths = getattr(module, "__path__", None)
        if package_paths is None:
            continue
        for package_path in package_paths:
            commands_dir = Path(package_path) / "management" / "commands"
            if not commands_dir.is_dir():
                continue
            for file_path in sorted(commands_dir.glob("*.py")):
                if file_path.name.startswith("_"):
                    continue
                name = file_path.stem
                discovered.append((name, f"{app}.management.commands.{name}.Command"))
    return discovered


def load_settings_commands(settings: Any) -> list[type[BaseCommand]]:
    """Eagerly import command classes listed in ``settings.COMMANDS``."""
    return [_import_command_class(import_path) for import_path in getattr(settings, "COMMANDS", [])]
