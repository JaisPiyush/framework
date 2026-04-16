"""Built-in ``shell`` command."""

from __future__ import annotations

import argparse
import asyncio
import code
import importlib
import sys
from typing import Any

from tortoise.models import Model

from framework.management import BaseCommand
from framework.settings import settings


def _load_shell_namespace(manager: Any) -> dict[str, Any]:
    """Build the interactive shell namespace."""
    namespace: dict[str, Any] = {"manager": manager, "settings": settings}
    installed_apps = getattr(settings, "INSTALLED_APPS", [])
    if installed_apps == ["__main__"]:
        namespace.update(vars(sys.modules["__main__"]))
        return namespace
    for app in installed_apps:
        try:
            module = importlib.import_module(f"{app}.models")
        except ImportError:
            continue
        for name, value in vars(module).items():
            if isinstance(value, type) and issubclass(value, Model) and value is not Model:
                namespace[name] = value
    return namespace


class Command(BaseCommand):
    """Open an async-aware project shell."""

    name = "shell"
    help = "Open an async REPL with project context loaded."
    requires_db = True

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add shell CLI flags."""
        parser.add_argument("--ipython", action="store_true")
        parser.add_argument("--plain", action="store_true")

    async def handle(self, **options: object) -> None:
        """Launch the best available shell implementation."""
        ipython = bool(options.get("ipython", False))
        plain = bool(options.get("plain", False))
        namespace = _load_shell_namespace(self._manager)
        namespace["await_"] = lambda coro: asyncio.get_event_loop().run_until_complete(coro)
        if not plain:
            if ipython:
                from IPython import start_ipython  # type: ignore[import-not-found]

                start_ipython(argv=[], user_ns=namespace)
                return
            try:
                from IPython import start_ipython

                start_ipython(argv=[], user_ns=namespace)
                return
            except ImportError:
                try:
                    from ptpython.repl import embed  # type: ignore[import-not-found]

                    await embed(globals=namespace, return_asyncio_coroutine=True)
                    return
                except ImportError:
                    pass
        code.interact(local=namespace)
