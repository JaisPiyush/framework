"""Integration tests for the ``runserver`` command."""

from __future__ import annotations

import uvicorn
from framework.manager import Manager


def test_runserver_command_delegates_to_uvicorn(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Running the default command path should invoke uvicorn."""
    called: list[tuple[str, int, bool]] = []

    def fake_run(app, host: str, port: int, reload: bool, **kwargs):  # type: ignore[no-untyped-def]
        called.append((host, port, reload))

    monkeypatch.setattr(uvicorn, "run", fake_run)
    manager = Manager()
    manager.run(
        router=None,
        settings={
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "TRANSPORTS": [],
            "INSTALLED_APPS": [],
        },
        argv=[],
    )
    assert called == [("127.0.0.1", 8000, False)]
