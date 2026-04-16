"""AppConfig dataclass and AppRegistry singleton for installed-app management."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field

from framework.exceptions.http import ImproperlyConfigured


@dataclass
class AppConfig:
    """Holds metadata about a single installed application.

    *name* is the full dotted import path (e.g. ``"apps.users"``).
    *label* defaults to the last component of *name* if not provided.
    """

    name: str
    label: str = field(default="")

    def __post_init__(self) -> None:
        """Derive label from name when not explicitly supplied."""
        if not self.label:
            self.label = self.name.rsplit(".", 1)[-1]


class AppRegistry:
    """Singleton registry of installed application configs.

    Call ``populate(installed_apps)`` once at startup.  Each entry in
    *installed_apps* is either:

    - a dotted path to an app package (e.g. ``"apps.users"``), or
    - a dotted path to an ``AppConfig`` subclass (e.g. ``"apps.users.apps.UsersConfig"``).
    """

    def __init__(self) -> None:
        """Initialise with an empty registry."""
        self._apps: dict[str, AppConfig] = {}
        self._populated: bool = False

    @property
    def apps(self) -> dict[str, AppConfig]:
        """Return the label → AppConfig mapping."""
        return self._apps

    def populate(self, installed_apps: list[str]) -> None:
        """Resolve *installed_apps* entries and register each ``AppConfig``.

        Duplicate labels raise ``ImproperlyConfigured`` naming both conflicting
        app names.  Idempotent: subsequent calls with the same list are no-ops.
        """
        if self._populated:
            return
        for entry in installed_apps:
            config = self._resolve_entry(entry)
            if config.label in self._apps:
                existing = self._apps[config.label]
                raise ImproperlyConfigured(
                    f"Two apps share the label '{config.label}': "
                    f"'{existing.name}' and '{config.name}'. "
                    "Set a unique 'label' on one of the AppConfig subclasses."
                )
            self._apps[config.label] = config
        self._populated = True

    def reset(self) -> None:
        """Clear the registry (used by tests only)."""
        self._apps = {}
        self._populated = False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_entry(self, entry: str) -> AppConfig:
        """Resolve a single INSTALLED_APPS entry to an AppConfig instance."""
        from framework.apps._file_entry import module_from_file, parse_file_entry

        # File-path entry: "/path/to/main.py:APP_CONFIG"
        file_entry = parse_file_entry(entry)
        if file_entry is not None:
            filepath, attr = file_entry
            module = module_from_file(filepath)
            if module is not None:
                app_config_dict = getattr(module, attr, None)
                if isinstance(app_config_dict, dict):
                    label = app_config_dict.get("label", filepath.stem)
                    return AppConfig(name=str(filepath), label=str(label))
            return AppConfig(name=str(filepath), label=filepath.stem)

        # Try importing as a dotted path to an AppConfig subclass first.
        if "." in entry:
            module_path, _, attr = entry.rpartition(".")
            try:
                mod = importlib.import_module(module_path)
                candidate = getattr(mod, attr, None)
                if candidate is not None and isinstance(candidate, type) and issubclass(
                    candidate, AppConfig
                ):
                    instance: AppConfig = candidate()
                    return instance
            except ImportError:
                pass  # fall through to treating the whole path as a package name

        # Treat the entire entry as an app package path.
        return AppConfig(name=entry)


# Module-level singleton.
app_registry: AppRegistry = AppRegistry()
