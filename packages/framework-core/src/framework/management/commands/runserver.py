"""Built-in ``runserver`` command."""

from __future__ import annotations

import argparse
from typing import Any

from framework.management import BaseCommand


class Command(BaseCommand):
    """Start the development server."""

    name = "runserver"
    help = "Start the development server."
    is_async = False

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add runserver CLI flags."""
        parser.add_argument("--host", default="127.0.0.1")
        parser.add_argument("--port", default=8000, type=int)
        parser.add_argument("--reload", action="store_true")

    def handle(self, **options: Any) -> None:
        """Delegate to ``Manager.runserver``."""
        self._manager.runserver(
            host=options["host"],
            port=options["port"],
            reload=options["reload"],
        )
