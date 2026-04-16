"""Registry for built-in, app, settings, and programmatic commands."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import cast

from framework.exceptions.http import ImproperlyConfigured
from framework.management.base import BaseCommand

BUILTIN_COMMAND_NAMES = {
    "check",
    "help",
    "makemigrations",
    "migrate",
    "routes",
    "runserver",
    "shell",
}


@dataclass
class _RegistryEntry:
    """Internal command registry entry."""

    target: type[BaseCommand] | str
    source: str


class CommandRegistry:
    """Hold all known management commands."""

    def __init__(self) -> None:
        """Initialise an empty registry."""
        self._commands: dict[str, _RegistryEntry] = {}

    def reset(self) -> None:
        """Clear all registered commands. Intended for tests."""
        self._commands.clear()

    def register(
        self,
        cmd_class: type[BaseCommand],
        *,
        source: str = "programmatic",
    ) -> None:
        """Register an eagerly loaded command class."""
        name = getattr(cmd_class, "name", "")
        if not name:
            raise ImproperlyConfigured(
                f"Command class '{cmd_class.__module__}.{cmd_class.__name__}' must define 'name'."
            )
        if source != "built-in" and name in BUILTIN_COMMAND_NAMES:
            raise ImproperlyConfigured(
                f"'{name}' is a built-in command and cannot be overridden."
            )
        if not issubclass(cmd_class, BaseCommand):
            raise ImproperlyConfigured(
                f"'{cmd_class.__module__}.{cmd_class.__name__}' is not a BaseCommand subclass."
            )
        existing = self._commands.get(name)
        if existing is not None:
            existing_target = existing.target
            existing_module = (
                existing_target
                if isinstance(existing_target, str)
                else f"{existing_target.__module__}.{existing_target.__name__}"
            )
            raise ImproperlyConfigured(
                f"Command name '{name}' is already registered by '{existing_module}' "
                f"and cannot also be provided by "
                f"'{cmd_class.__module__}.{cmd_class.__name__}'."
            )
        self._commands[name] = _RegistryEntry(target=cmd_class, source=source)

    def register_lazy(
        self,
        name: str,
        import_path: str,
        *,
        source: str | None = None,
    ) -> None:
        """Register a lazily imported command."""
        if name in BUILTIN_COMMAND_NAMES:
            raise ImproperlyConfigured(f"'{name}' is a built-in command and cannot be overridden.")
        if name in self._commands:
            existing = self._commands[name].target
            existing_module = existing if isinstance(existing, str) else existing.__module__
            raise ImproperlyConfigured(
                f"Command name '{name}' is already registered by '{existing_module}'."
            )
        resolved_source = source or import_path.split(".management.commands.", 1)[0]
        self._commands[name] = _RegistryEntry(target=import_path, source=resolved_source)

    def get(self, name: str) -> type[BaseCommand] | None:
        """Return the command class registered under *name*."""
        entry = self._commands.get(name)
        if entry is None:
            return None
        if isinstance(entry.target, str):
            module_path, _, class_name = entry.target.rpartition(".")
            module = importlib.import_module(module_path)
            cmd_class = getattr(module, class_name, None)
            if cmd_class is None or not isinstance(cmd_class, type) or not issubclass(
                cmd_class, BaseCommand
            ):
                raise ImproperlyConfigured(
                    f"Lazy command '{entry.target}' did not resolve to a BaseCommand subclass."
                )
            entry.target = cmd_class
        return cast(type[BaseCommand], entry.target)

    def all(self) -> dict[str, type[BaseCommand] | str]:
        """Return a name-to-target mapping."""
        return {name: entry.target for name, entry in self._commands.items()}

    def list_by_source(self) -> dict[str, list[str]]:
        """Return command names grouped by registration source."""
        grouped: dict[str, list[str]] = {}
        for name, entry in self._commands.items():
            grouped.setdefault(entry.source, []).append(name)
        for names in grouped.values():
            names.sort()
        return dict(sorted(grouped.items(), key=lambda item: item[0]))


registry = CommandRegistry()
