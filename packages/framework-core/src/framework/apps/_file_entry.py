"""Utilities for parsing file-path INSTALLED_APPS entries.

Supports the format ``"/absolute/path/to/file.py:ATTR_NAME"`` which allows
single-file apps to point directly at an ``APP_CONFIG`` dict without needing
a package structure.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType


def parse_file_entry(entry: str) -> tuple[Path, str] | None:
    """If *entry* matches ``"filepath:attr"``, return ``(Path(filepath), attr)``.

    Returns ``None`` for plain module paths (e.g. ``"apps.users"`` or
    ``"__main__"``).  The filepath must have a file extension (e.g. ``.py``)
    to be distinguished from a dotted module path that happens to contain a
    colon-separated attribute (not a valid Python identifier anyway, but
    defensive).
    """
    if ":" not in entry:
        return None
    filepath_str, _, attr = entry.partition(":")
    if not attr:
        return None
    p = Path(filepath_str)
    # Require a suffix so we don't confuse "module:attr" style with file paths.
    if not p.suffix:
        return None
    return p.resolve(), attr


def module_from_file(filepath: Path) -> ModuleType | None:
    """Return the already-loaded ``sys.modules`` entry whose ``__file__`` matches *filepath*.

    Returns ``None`` if no loaded module matches.
    """
    target = str(filepath.resolve())
    for mod in sys.modules.values():
        mod_file = getattr(mod, "__file__", None)
        if mod_file and str(Path(mod_file).resolve()) == target:
            return mod
    return None
