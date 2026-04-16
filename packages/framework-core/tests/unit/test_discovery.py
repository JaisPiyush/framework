"""Unit tests for ``framework.management.discovery``."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from framework.exceptions.http import ImproperlyConfigured
from framework.management.discovery import discover_app_commands, load_settings_commands
from framework.settings import configure_from_dict


def _write(path: Path, content: str) -> None:
    """Write helper for discovery fixtures."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_discover_app_commands_finds_commands(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apps with a management/commands package should be discovered."""
    app_root = tmp_path / "apps" / "blog"
    _write(app_root / "__init__.py", "")
    _write(app_root / "management" / "__init__.py", "")
    _write(app_root / "management" / "commands" / "__init__.py", "")
    _write(
        app_root / "management" / "commands" / "reindex.py",
        "from framework.management import BaseCommand\n"
        "class Command(BaseCommand):\n"
        "    name = 'reindex'\n"
        "    async def handle(self, **options):\n"
        "        return None\n",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    discovered = discover_app_commands(["apps.blog"])
    assert discovered == [("reindex", "apps.blog.management.commands.reindex.Command")]


def test_discover_app_commands_skips_missing_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Apps without management commands should be ignored."""
    app_root = tmp_path / "apps" / "empty"
    _write(app_root / "__init__.py", "")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert discover_app_commands(["apps.empty"]) == []


def test_load_settings_commands_imports_classes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``settings.COMMANDS`` should resolve eagerly."""
    project_root = tmp_path / "project" / "commands"
    _write(tmp_path / "project" / "__init__.py", "")
    _write(project_root / "__init__.py", "")
    _write(
        project_root / "cleanup.py",
        "from framework.management import BaseCommand\n"
        "class Command(BaseCommand):\n"
        "    name = 'cleanup'\n"
        "    async def handle(self, **options):\n"
        "        return None\n",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "COMMANDS": ["project.commands.cleanup.Command"],
        }
    )
    command_classes = load_settings_commands(sys.modules["framework.settings"].settings)
    assert [command.name for command in command_classes] == ["cleanup"]


def test_load_settings_commands_invalid_path_raises() -> None:
    """Invalid settings command paths should fail fast."""
    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "COMMANDS": ["project.commands.cleanup.Missing"],
        }
    )
    with pytest.raises(ImproperlyConfigured):
        load_settings_commands(sys.modules["framework.settings"].settings)
