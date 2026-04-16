"""Unit tests for ``framework.management.registry``."""

from __future__ import annotations

import types

import pytest
from framework.exceptions.http import ImproperlyConfigured
from framework.management import BaseCommand
from framework.management.registry import registry


class AlphaCommand(BaseCommand):
    """Simple command for registry tests."""

    name = "alpha"

    async def handle(self, **options: object) -> None:
        return None


class BetaCommand(BaseCommand):
    """Another simple command for registry tests."""

    name = "alpha"

    async def handle(self, **options: object) -> None:
        return None


def test_registering_duplicate_command_name_raises() -> None:
    """Duplicate command names should be rejected."""
    registry.register(AlphaCommand)
    with pytest.raises(ImproperlyConfigured, match="already registered"):
        registry.register(BetaCommand)


def test_registering_builtin_name_is_rejected() -> None:
    """User commands cannot override built-in command names."""

    class MigrateCommand(BaseCommand):
        name = "migrate"

        async def handle(self, **options: object) -> None:
            return None

    with pytest.raises(ImproperlyConfigured, match="built-in command"):
        registry.register(MigrateCommand)


def test_lazy_registration_imports_only_on_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lazy commands should not be imported until requested."""
    imported: list[str] = []
    module = types.ModuleType("tests.fake_commands")

    class LazyCommand(BaseCommand):
        name = "lazy"

        async def handle(self, **options: object) -> None:
            return None

    module.Command = LazyCommand

    def fake_import(name: str) -> types.ModuleType:
        imported.append(name)
        return module

    monkeypatch.setattr("importlib.import_module", fake_import)
    registry.register_lazy("lazy", "tests.fake_commands.Command")
    assert imported == []
    resolved = registry.get("lazy")
    assert resolved is LazyCommand
    assert imported == ["tests.fake_commands"]


def test_get_caches_lazy_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolved lazy commands should be cached after the first import."""
    module = types.ModuleType("tests.cached_commands")

    class CachedCommand(BaseCommand):
        name = "cached"

        async def handle(self, **options: object) -> None:
            return None

    module.Command = CachedCommand
    calls = 0

    def fake_import(name: str) -> types.ModuleType:
        nonlocal calls
        calls += 1
        return module

    monkeypatch.setattr("importlib.import_module", fake_import)
    registry.register_lazy("cached", "tests.cached_commands.Command")
    assert registry.get("cached") is CachedCommand
    assert registry.get("cached") is CachedCommand
    assert calls == 1
