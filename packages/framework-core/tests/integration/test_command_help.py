"""Integration tests for the ``help`` command."""

from __future__ import annotations

import io
import sys

from framework.management import BaseCommand
from framework.manager import Manager


class CleanupCommand(BaseCommand):
    """Project command used in help output tests."""

    name = "cleanup"
    help = "Delete expired records."

    async def handle(self, **options: object) -> None:
        return None


def test_help_groups_commands(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Help output should group built-in and project commands."""
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stdout)
    manager = Manager()
    manager.register_command(CleanupCommand)
    manager.run(
        settings={
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "INSTALLED_APPS": [],
        },
        argv=["help"],
    )
    output = stdout.getvalue()
    assert "Built-in commands:" in output
    assert "Project commands:" in output
    assert "cleanup" in output
