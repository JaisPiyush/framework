"""Unit tests for ``framework.management.dispatcher``."""

from __future__ import annotations

import io
import sys

import pytest
from framework.management import BaseCommand, CommandError
from framework.management.dispatcher import dispatch
from framework.management.registry import registry
from framework.manager import Manager
from framework.settings import configure_from_dict


class SuccessCommand(BaseCommand):
    """Command that records its execution."""

    name = "success"
    ran = False

    async def handle(self, **options: object) -> None:
        type(self).ran = True


class FailureCommand(BaseCommand):
    """Command that raises ``CommandError``."""

    name = "failure"

    async def handle(self, **options: object) -> None:
        raise CommandError("bad")


@pytest.mark.asyncio
async def test_unknown_command_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unknown commands should print available commands and exit 2."""
    configure_from_dict({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)
    with pytest.raises(SystemExit) as exc_info:
        await dispatch("missing", [], manager=Manager())
    assert exc_info.value.code == 2
    assert "Unknown command: 'missing'" in stderr.getvalue()


@pytest.mark.asyncio
async def test_known_command_executes() -> None:
    """Known commands should be instantiated and run."""
    configure_from_dict({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    registry.register(SuccessCommand)
    await dispatch("success", [], manager=Manager())
    assert SuccessCommand.ran is True


@pytest.mark.asyncio
async def test_command_error_exits_1(monkeypatch: pytest.MonkeyPatch) -> None:
    """CommandError should propagate as exit code 1."""
    configure_from_dict({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    registry.register(FailureCommand)
    stderr = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stderr)
    with pytest.raises(SystemExit) as exc_info:
        await dispatch("failure", [], manager=Manager())
    assert exc_info.value.code == 1
    assert "bad" in stderr.getvalue()
