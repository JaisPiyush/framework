"""Django-style lazy settings system with contextvar-safe override support."""

from __future__ import annotations

import importlib
import os
from collections.abc import Generator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

from framework.exceptions.http import ImproperlyConfigured
from framework.settings.defaults import DEFAULTS
from framework.settings.overrides import (
    _override_stack,  # noqa: F401  (re-exported for internal use)
    get_active_override,
)
from framework.settings.overrides import (
    override_settings as _override_settings_impl,
)

_UNSET: object = object()


class LazySettings:
    """Proxy that forwards attribute access to a configured settings namespace.

    Configuration is one-shot: call exactly one of ``configure_from_dict``,
    ``configure_from_module``, or ``configure_from_env``.  Accessing any
    attribute before configuration raises ``ImproperlyConfigured``.

    ``override_settings`` may temporarily replace individual values without
    violating the one-shot rule.
    """

    def __init__(self) -> None:
        """Initialise in the unconfigured state."""
        self._wrapped: SimpleNamespace | None = None

    def _require_configured(self) -> SimpleNamespace:
        """Return the underlying namespace, raising if not yet configured."""
        if self._wrapped is None:
            raise ImproperlyConfigured(
                "Framework settings have not been configured. "
                "Call configure_from_dict(), configure_from_module(), or "
                "configure_from_env() before accessing settings."
            )
        return self._wrapped

    def __getattr__(self, name: str) -> Any:
        """Proxy attribute access; active overrides take precedence."""
        if name.startswith("_"):
            raise AttributeError(name)
        found, value = get_active_override(name)
        if found:
            return value
        ns = self._require_configured()
        try:
            return getattr(ns, name)
        except AttributeError:
            raise AttributeError(
                f"Settings has no attribute '{name}'. "
                "Check your configuration or the defaults."
            ) from None

    def _configure(self, namespace: SimpleNamespace) -> None:
        """Internal: store the namespace, raising if already set."""
        if self._wrapped is not None:
            raise ImproperlyConfigured(
                "Settings have already been configured. "
                "Call configure_* only once per process. "
                "Use override_settings() for temporary changes."
            )
        self._wrapped = namespace

    def _reset(self) -> None:
        """Internal: clear configuration (used by tests only)."""
        self._wrapped = None


def _apply_defaults(source: dict[str, Any]) -> SimpleNamespace:
    """Merge *source* over DEFAULTS and return a SimpleNamespace."""
    merged = {**DEFAULTS, **source}
    return SimpleNamespace(**merged)


# Module-level singleton — this is the object callers import.
settings: LazySettings = LazySettings()


def configure_from_dict(d: dict[str, Any]) -> None:
    """Configure the global settings from a plain dictionary.

    Missing keys are filled with framework defaults.  Raises
    ``ImproperlyConfigured`` if called more than once.
    """
    ns = _apply_defaults(d)
    settings._configure(ns)


def configure_from_module(dotted_path: str) -> None:
    """Configure settings by importing *dotted_path* as a Python module.

    Every uppercase attribute on the module becomes a setting.  Defaults apply
    for attributes not present on the module.
    """
    try:
        mod = importlib.import_module(dotted_path)
    except ImportError as exc:
        raise ImproperlyConfigured(
            f"Could not import settings module '{dotted_path}': {exc}"
        ) from exc
    d = {k: getattr(mod, k) for k in dir(mod) if k.isupper()}
    ns = _apply_defaults(d)
    settings._configure(ns)


def configure_from_env() -> None:
    """Configure settings from the ``FRAMEWORK_SETTINGS_MODULE`` environment variable.

    Raises ``ImproperlyConfigured`` if the variable is not set.
    """
    module_path = os.environ.get("FRAMEWORK_SETTINGS_MODULE")
    if not module_path:
        raise ImproperlyConfigured(
            "FRAMEWORK_SETTINGS_MODULE environment variable is not set. "
            "Set it to a dotted Python module path (e.g. 'myproject.settings')."
        )
    configure_from_module(module_path)


@contextmanager
def override_settings(**kwargs: Any) -> Generator[None, None, None]:
    """Temporarily override one or more settings values within a ``with`` block.

    Safe for concurrent async code (ContextVar-based).  Restores previous
    values on exit, even if an exception is raised.

    Example::

        with override_settings(DEBUG=True):
            assert settings.DEBUG is True
    """
    with _override_settings_impl(**kwargs):
        yield


__all__ = [
    "ImproperlyConfigured",
    "LazySettings",
    "configure_from_dict",
    "configure_from_env",
    "configure_from_module",
    "override_settings",
    "settings",
]
