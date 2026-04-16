"""Unit tests for ``framework.management.base``."""

from __future__ import annotations

import argparse
import io
import sys

import pytest
from framework.management import BaseCommand, CommandError
from framework.manager import Manager
from framework.settings import configure_from_dict


class EchoCommand(BaseCommand):
    """Test command that records parsed options."""

    name = "echo"

    def __init__(self) -> None:
        """Initialise state and validate command metadata."""
        super().__init__()
        self.seen: dict[str, object] | None = None

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register a sample CLI flag."""
        parser.add_argument("--foo", default="bar")

    async def handle(self, **options: object) -> None:
        """Capture parsed options."""
        self.seen = options


class ErrorCommand(BaseCommand):
    """Test command that raises CommandError."""

    name = "error"

    async def handle(self, **options: object) -> None:
        """Raise a user-facing command error."""
        raise CommandError("oops")


def test_missing_name_raises() -> None:
    """Commands without ``name`` should fail at instantiation."""

    class MissingName(BaseCommand):
        async def handle(self, **options: object) -> None:
            return None

    with pytest.raises(TypeError, match="name"):
        MissingName()


@pytest.mark.asyncio
async def test_handle_is_awaited_and_arguments_are_passed() -> None:
    """Parsed arguments should flow through to ``handle``."""
    configure_from_dict({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    command = EchoCommand()
    manager = Manager()
    await command._run(["--foo", "baz"], manager=manager)
    assert command.seen == {"foo": "baz"}


@pytest.mark.asyncio
async def test_command_error_exits_with_code_1(monkeypatch: pytest.MonkeyPatch) -> None:
    """``CommandError`` should print to stderr and exit 1."""
    configure_from_dict({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    command = ErrorCommand()
    manager = Manager()
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)
    with pytest.raises(SystemExit) as exc_info:
        await command._run([], manager=manager)
    assert exc_info.value.code == 1
    assert "oops" in stderr.getvalue()


def test_styling_respects_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    """ANSI styling should appear only when the output stream is a TTY."""
    command = EchoCommand()
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(stdout, "isatty", lambda: True)
    command.success("done")
    assert "\033[32m" in stdout.getvalue()

    plain_stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdout", plain_stdout)
    monkeypatch.setattr(plain_stdout, "isatty", lambda: False)
    command.success("done")
    assert plain_stdout.getvalue() == "done\n"
