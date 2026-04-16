"""Built-in ``makemigrations`` command."""

from __future__ import annotations

import argparse

from framework.management import BaseCommand, CommandError
from framework.migrations import make_migrations


class Command(BaseCommand):
    """Generate migration files for model changes."""

    name = "makemigrations"
    help = "Generate migration files for model changes."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add makemigrations CLI flags."""
        parser.add_argument("--app", default=None)
        parser.add_argument("--name", default=None)

    async def handle(self, **options: object) -> None:
        """Generate migration files and print their paths."""
        app = options.get("app")
        name = options.get("name")
        try:
            paths = await make_migrations(
                manager=self._manager,
                app=app if isinstance(app, str) else None,
                name=name if isinstance(name, str) else None,
            )
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        for path in paths:
            self.write(str(path))
