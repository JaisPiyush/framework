"""Built-in ``migrate`` command."""

from __future__ import annotations

import argparse

from framework.management import BaseCommand, CommandError
from framework.migrations import migrate


class Command(BaseCommand):
    """Apply pending database migrations."""

    name = "migrate"
    help = "Apply database migrations."
    requires_db = False

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add migrate CLI flags."""
        parser.add_argument("--app", default=None)
        parser.add_argument("--fake", action="store_true")

    async def handle(self, **options: object) -> None:
        """Run Aerich upgrades and report the applied count."""
        app = options.get("app")
        fake = bool(options.get("fake", False))
        try:
            applied = await migrate(
                manager=self._manager,
                app=app if isinstance(app, str) else None,
                fake=fake,
            )
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        self.success(f"Applied {applied} migrations.")
