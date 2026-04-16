"""Built-in ``help`` command."""

from __future__ import annotations

import argparse

from framework.management import BaseCommand, CommandError
from framework.management.registry import registry


class Command(BaseCommand):
    """Show available commands or command-specific help."""

    name = "help"
    help = "Show this help message."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add the optional command name."""
        parser.add_argument("command", nargs="?")

    async def handle(self, **options: object) -> None:
        """Render global or per-command help."""
        command = options.get("command")
        command_name = command if isinstance(command, str) else None
        if command_name:
            cmd_class = registry.get(command_name)
            if cmd_class is None:
                raise CommandError(f"Unknown command: '{command_name}'")
            cmd_class()._build_parser().print_help()
            return

        grouped = registry.list_by_source()
        if "built-in" in grouped:
            self.write("Built-in commands:")
            for name in grouped["built-in"]:
                cmd_class = registry.get(name)
                help_text = cmd_class.help if cmd_class is not None else ""
                self.write(f"  {name:<20} {help_text}")
            self.write()
        app_sources = [source for source in grouped if source.startswith("apps.")]
        if app_sources:
            self.write("App commands:")
            for source in app_sources:
                label = source.rsplit(".", 1)[-1]
                self.write(f"  [{label}]")
                for name in grouped[source]:
                    cmd_class = registry.get(name)
                    self.write(f"    {name:<18} {cmd_class.help if cmd_class is not None else ''}")
            self.write()
        project_sources = [source for source in grouped if source in {"programmatic", "settings"}]
        if project_sources:
            self.write("Project commands:")
            for source in project_sources:
                for name in grouped[source]:
                    cmd_class = registry.get(name)
                    self.write(f"  {name:<20} {cmd_class.help if cmd_class is not None else ''}")
            self.write()
        self.write("Run 'python manage.py <command> --help' for command-specific options.")
