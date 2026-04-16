"""Integration tests for the ``check`` command."""

from __future__ import annotations

import importlib
import io
import sys
from pathlib import Path

from framework.manager import Manager


def test_check_reports_ok(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """A valid configuration should pass the check command."""
    project_root = tmp_path / "project"
    project_root.mkdir(parents=True)
    (project_root / "__init__.py").write_text("")
    (project_root / "urls.py").write_text(
        "from framework.router import Router\n"
        "router = Router()\n"
        "@router.get('/health')\n"
        "async def health():\n"
        "    return {'ok': True}\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("project", None)
    sys.modules.pop("project.urls", None)
    importlib.invalidate_caches()
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stdout)
    manager = Manager()
    manager.run(
        settings={
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": ["*"],
            "ROOT_ROUTER": "project.urls.router",
            "INSTALLED_APPS": [],
        },
        argv=["check"],
    )
    assert "System check identified no issues." in stdout.getvalue()
