"""Command dispatch helpers."""

from __future__ import annotations

import sys
import traceback
from typing import TYPE_CHECKING

from framework.management.registry import registry
from framework.settings import settings

if TYPE_CHECKING:
    from framework.manager import Manager


def _format_available_commands() -> str:
    """Return a human-readable available command listing."""
    grouped = registry.list_by_source()
    lines = ["Available commands:"]
    for source, names in grouped.items():
        lines.append(f"  {source}: {', '.join(names)}")
    return "\n".join(lines)


async def dispatch(command_name: str, argv: list[str], *, manager: Manager) -> None:
    """Resolve *command_name* from the registry and execute it."""
    cmd_class = registry.get(command_name)
    if cmd_class is None:
        print(f"Unknown command: '{command_name}'", file=sys.stderr)
        print(_format_available_commands(), file=sys.stderr)
        raise SystemExit(2)

    try:
        command = cmd_class()
        await command._run(argv, manager=manager)
    except SystemExit:
        raise
    except Exception as exc:
        if getattr(settings, "DEBUG", False):
            traceback.print_exc()
        else:
            print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


def dispatch_sync(command_name: str, argv: list[str], *, manager: Manager) -> None:
    """Resolve *command_name* from the registry and execute it synchronously."""
    cmd_class = registry.get(command_name)
    if cmd_class is None:
        print(f"Unknown command: '{command_name}'", file=sys.stderr)
        print(_format_available_commands(), file=sys.stderr)
        raise SystemExit(2)

    try:
        command = cmd_class()
        command._run_sync(argv, manager=manager)
    except SystemExit:
        raise
    except Exception as exc:
        if getattr(settings, "DEBUG", False):
            traceback.print_exc()
        else:
            print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
