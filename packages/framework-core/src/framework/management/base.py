"""Base class for async management commands."""

from __future__ import annotations

import argparse
import inspect
import sys
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar

from framework.management.exceptions import CommandError

if TYPE_CHECKING:
    from framework.manager import Manager

_ANSI = {
    "error": "\033[31m",
    "success": "\033[32m",
    "warning": "\033[33m",
}


class BaseCommand(ABC):
    """Base class for framework management commands."""

    name: ClassVar[str]
    help: ClassVar[str] = ""
    is_async: ClassVar[bool] = True
    requires_settings: ClassVar[bool] = True
    requires_db: ClassVar[bool] = False
    _manager: Manager

    def __init__(self) -> None:
        """Validate required class attributes on instantiation."""
        name = getattr(type(self), "name", "")
        if not name:
            raise TypeError(f"{type(self).__name__} must define a non-empty 'name' attribute.")
        
        is_async = getattr(type(self), "is_async", True)
        if is_async and not inspect.iscoroutinefunction(type(self).handle):
            raise TypeError(f"{type(self).__name__}.handle() must be declared with 'async def'.")
        elif not is_async and inspect.iscoroutinefunction(type(self).handle):
            raise TypeError(f"{type(self).__name__}.handle() must be declared with 'def'.")

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:  # noqa: B027
        """Override to add CLI arguments."""

    @abstractmethod
    async def handle(self, **options: Any) -> None:
        """Execute the command."""

    def _build_parser(self) -> argparse.ArgumentParser:
        """Return the argparse parser for this command."""
        parser = argparse.ArgumentParser(prog=self.name, description=self.help or None)
        self.add_arguments(parser)
        return parser

    def _supports_style(self, *, stderr: bool = False) -> bool:
        """Return ``True`` when terminal styling should be emitted."""
        stream = sys.stderr if stderr else sys.stdout
        return bool(getattr(stream, "isatty", lambda: False)())

    def _emit(self, message: str, *, style: str | None = None, stderr: bool = False) -> None:
        """Write a message to stdout/stderr, applying style when supported."""
        stream = sys.stderr if stderr else sys.stdout
        text = message
        if style is not None and self._supports_style(stderr=stderr):
            text = f"{_ANSI[style]}{message}\033[0m"
        print(text, file=stream)

    def write(self, msg: str = "", *, style: str | None = None) -> None:
        """Write to stdout."""
        self._emit(msg, style=style, stderr=False)

    def error(self, msg: str) -> None:
        """Write an error to stderr."""
        self._emit(msg, style="error", stderr=True)

    def success(self, msg: str) -> None:
        """Write a success message to stdout."""
        self._emit(msg, style="success", stderr=False)

    def warning(self, msg: str) -> None:
        """Write a warning to stdout."""
        self._emit(msg, style="warning", stderr=False)

    async def _run(self, argv: list[str], *, manager: Manager) -> None:
        """Parse args, ensure prerequisites, and call ``handle`` asynchronously."""
        parser = self._build_parser()
        try:
            namespace = parser.parse_args(argv)
        except SystemExit as exc:
            raise SystemExit(exc.code) from None

        try:
            if self.requires_settings:
                manager._ensure_configured()
            if self.requires_db:
                await manager._ensure_db_ready()
            self._manager = manager
            await self.handle(**vars(namespace))
        except CommandError as exc:
            self.error(str(exc))
            raise SystemExit(1) from exc

    def _run_sync(self, argv: list[str], *, manager: Manager) -> None:
        """Parse args, ensure prerequisites, and call ``handle`` synchronously."""
        parser = self._build_parser()
        try:
            namespace = parser.parse_args(argv)
        except SystemExit as exc:
            raise SystemExit(exc.code) from None

        try:
            if self.requires_settings:
                manager._ensure_configured()
            if self.requires_db:
                import asyncio
                asyncio.run(manager._ensure_db_ready())
            self._manager = manager
            # Handle is synchronous
            self.handle(**vars(namespace))  # type: ignore[misc]
        except CommandError as exc:
            self.error(str(exc))
            raise SystemExit(1) from exc
