"""Unit tests for ``framework.migrations.aerich_adapter``."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest
from framework.manager import Manager
from framework.migrations.aerich_adapter import make_migrations, migrate
from framework.settings import configure_from_dict


class FakeAerichCommand:
    """Minimal fake Aerich command used for adapter tests."""

    def __init__(self, *, tortoise_config, app, location):  # type: ignore[no-untyped-def]
        self.tortoise_config = tortoise_config
        self.app = app
        self.location = Path(location)

    async def init(self) -> None:
        self.location.mkdir(parents=True, exist_ok=True)

    async def init_db(self, safe: bool = True) -> None:
        target = self.location / self.app
        target.mkdir(parents=True, exist_ok=True)
        (target / "0_init.py").write_text("# init\n")

    async def migrate(self, name: str | None = None) -> None:
        target = self.location / self.app
        target.mkdir(parents=True, exist_ok=True)
        next_file = target / f"{1 if name is None else 2}_{name or 'auto'}.py"
        next_file.write_text("# migration\n")

    async def upgrade(self, fake: bool = False) -> list[str]:
        return ["0_init", "1_auto"]


@pytest.mark.asyncio
async def test_make_migrations_creates_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fresh projects should create initial migration files."""
    fake_module = ModuleType("aerich")
    fake_module.Command = FakeAerichCommand
    monkeypatch.setitem(sys.modules, "aerich", fake_module)

    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "__init__.py").write_text("")
    (project_root / "urls.py").write_text("router = object()\n")
    app_root = tmp_path / "apps" / "content"
    app_root.mkdir(parents=True)
    (tmp_path / "apps" / "__init__.py").write_text("")
    (app_root / "__init__.py").write_text("")
    (app_root / "models.py").write_text(
        "from framework.orm import Model, fields\n"
        "class Article(Model):\n"
        " id = fields.IntField(pk=True)\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("project", None)
    sys.modules.pop("project.urls", None)
    importlib.invalidate_caches()

    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "INSTALLED_APPS": ["apps.content"],
            "ROOT_ROUTER": "project.urls.router",
        }
    )
    manager = Manager()
    created = await make_migrations(manager, app="content")
    assert any(path.name == "0_init.py" for path in created)


@pytest.mark.asyncio
async def test_migrate_returns_applied_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Upgrade results should be counted and returned."""
    fake_module = ModuleType("aerich")
    fake_module.Command = FakeAerichCommand
    monkeypatch.setitem(sys.modules, "aerich", fake_module)
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "__init__.py").write_text("")
    (project_root / "urls.py").write_text("router = object()\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("project", None)
    sys.modules.pop("project.urls", None)
    importlib.invalidate_caches()
    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "INSTALLED_APPS": [],
            "ROOT_ROUTER": "project.urls.router",
        }
    )
    manager = Manager()
    applied = await migrate(manager)
    assert applied == 2
