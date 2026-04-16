"""Integration tests for the ``shell`` command."""

from __future__ import annotations

import sys
import types

from framework.manager import Manager


def test_shell_uses_ipython_when_available(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Shell should prefer IPython when present."""
    seen: list[dict[str, object]] = []
    fake_module = types.SimpleNamespace(
        start_ipython=lambda argv, user_ns: seen.append(user_ns)  # type: ignore[no-untyped-def]
    )
    monkeypatch.setitem(sys.modules, "IPython", fake_module)
    manager = Manager()
    manager.run(
        settings={
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "INSTALLED_APPS": [],
        },
        argv=["shell", "--ipython"],
    )
    assert seen
    assert "manager" in seen[0]
    assert "settings" in seen[0]
