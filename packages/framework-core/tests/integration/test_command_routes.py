"""Integration tests for the ``routes`` command."""

from __future__ import annotations

import importlib
import io
import sys
from pathlib import Path

from framework.manager import Manager


def test_routes_prints_table(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Routes command should print the resolved table."""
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
            "ROOT_ROUTER": "project.urls.router",
            "INSTALLED_APPS": [],
        },
        argv=["routes"],
    )
    output = stdout.getvalue()
    assert "METHOD PATH NAME HANDLER TRANSPORTS" in output
    assert "/health" in output
