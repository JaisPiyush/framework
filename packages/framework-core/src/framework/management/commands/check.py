"""Built-in ``check`` command."""

from __future__ import annotations

import importlib
from typing import Any, cast

from framework.auth.base import BaseAuthentication
from framework.exceptions.http import ImproperlyConfigured
from framework.management import BaseCommand, CommandError
from framework.management.discovery import load_settings_commands
from framework.resolution import build_plan
from framework.settings import settings


def _import_class(path: str) -> type[Any]:
    """Import and return the class at *path*."""
    module_path, _, class_name = path.rpartition(".")
    module = importlib.import_module(module_path)
    value = getattr(module, class_name, None)
    if value is None or not isinstance(value, type):
        raise ImproperlyConfigured(f"'{path}' could not be imported.")
    return cast(type[Any], value)


class Command(BaseCommand):
    """Validate project configuration."""

    name = "check"
    help = "Validate project configuration."

    async def handle(self, **options: object) -> None:
        """Run the built-in configuration checks."""
        errors: list[str] = []
        if not getattr(settings, "DEBUG", False) and not getattr(settings, "ALLOWED_HOSTS", []):
            errors.append("ALLOWED_HOSTS must be non-empty when DEBUG=False.")
        for middleware in getattr(settings, "MIDDLEWARE", []):
            try:
                self._manager._load_middleware_class(middleware)
            except Exception as exc:
                errors.append(str(exc))
        for backend_path in getattr(settings, "AUTHENTICATION_BACKENDS", []):
            try:
                backend = _import_class(backend_path)
                if not issubclass(backend, BaseAuthentication):
                    raise ImproperlyConfigured(
                        f"Authentication backend '{backend_path}' must subclass BaseAuthentication."
                    )
            except Exception as exc:
                errors.append(str(exc))
        try:
            load_settings_commands(settings)
        except Exception as exc:
            errors.append(str(exc))
        try:
            router = self._manager._load_root_router()
            for record in router.build():
                build_plan(record.endpoint, record.path)
        except Exception as exc:
            errors.append(str(exc))
        if errors:
            for error in errors:
                self.error(error)
            raise CommandError("Configuration check failed.")
        self.success("System check identified no issues.")
