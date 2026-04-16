"""frcli — framework command-line entry point.

Manager path formats
--------------------
File-path (detected by ``.py`` suffix before the colon):
    ./main.py:manager          # relative to cwd
    /abs/path/main.py:manager  # absolute path
    main.py:manager            # bare filename, resolved from cwd

Module path (standard Python import, cwd is always on sys.path):
    main.manager               # splits on last dot
    myapp.project.urls.router  # splits on last dot
    main:manager               # explicit colon separator

Entry-point modules loaded via the module-path format are imported as
top-level modules, so they **must** use absolute imports.  Relative imports
(``from .foo import ...``) only work inside proper package members.
Use the file-path format or absolute imports in your entry-point file.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import types
from pathlib import Path


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _filepath_attr(import_path: str) -> tuple[Path, str] | None:
    """If *import_path* looks like ``"some/path.py:attr"``, return ``(Path, attr)``.

    Detection heuristic: the segment before the *first* ``:`` must end with
    ``.py``.  This avoids misinterpreting ``"myapp.module:attr"`` as a file
    path while cleanly handling ``"./main.py:manager"`` and ``"main.py:manager"``.
    """
    colon = import_path.find(":")
    if colon < 0:
        return None
    maybe_file = import_path[:colon]
    attr = import_path[colon + 1:]
    if not maybe_file.endswith(".py") or not attr:
        return None
    p = Path(maybe_file)
    if not p.is_absolute():
        p = Path(os.getcwd()) / p
    return p.resolve(), attr


def _load_from_file(filepath: Path) -> types.ModuleType:
    """Load *filepath* as a module.

    The file's parent directory is inserted into ``sys.path`` so that
    absolute imports of sibling modules work (e.g. ``from models import Task``
    when ``models.py`` lives next to the entry-point file).

    The module is registered under its stem name (e.g. ``main``) in
    ``sys.modules`` so that it can be referenced by the framework and other
    modules.

    .. note::
        Entry-point files loaded this way are top-level modules and therefore
        **cannot** use relative imports (``from .foo import ...``).  Use
        absolute imports instead.
    """
    if not filepath.exists():
        raise ImportError(f"File not found: {filepath}")

    pkg_dir = str(filepath.parent)
    if pkg_dir not in sys.path:
        sys.path.insert(0, pkg_dir)

    module_name = filepath.stem
    spec = importlib.util.spec_from_file_location(module_name, filepath)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot create a module spec for {filepath}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)  # type: ignore[union-attr]
    except ImportError as exc:
        del sys.modules[module_name]
        _raise_import_error(module_name, exc, filepath=filepath)
    return module


def _import_module(module_name: str) -> types.ModuleType:
    """Import *module_name* via :func:`importlib.import_module` with a clear error."""
    try:
        return importlib.import_module(module_name)
    except ImportError as exc:
        _raise_import_error(module_name, exc)


def _raise_import_error(module_name: str, exc: ImportError, filepath: Path | None = None) -> None:
    msg = str(exc)
    source = str(filepath) if filepath else f"'{module_name}'"
    if "relative import" in msg:
        raise ImportError(
            f"Cannot load {source}: {msg}\n\n"
            "Entry-point modules are loaded as top-level scripts and cannot use "
            "relative imports (from .foo import ...).  "
            "Replace relative imports with absolute ones "
            "(e.g. 'from models import Task' instead of 'from .models import Task'), "
            "or reorganise the entry point into a proper package."
        ) from exc
    raise ImportError(f"Cannot import '{module_name}': {msg}") from exc


def _get_attr(module: types.ModuleType, attr: str, import_path: str) -> object:
    obj = getattr(module, attr, _MISSING)
    if obj is _MISSING:
        raise AttributeError(
            f"Module '{module.__name__}' has no attribute '{attr}'. "
            f"Check the manager path: '{import_path}'."
        )
    return obj


_MISSING = object()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_manager(import_path: str) -> object:
    """Resolve *import_path* and return the manager object.

    See module docstring for supported formats.
    """
    # ── File-path format ─────────────────────────────────────────────────────
    file_entry = _filepath_attr(import_path)
    if file_entry is not None:
        filepath, attr = file_entry
        module = _load_from_file(filepath)
        return _get_attr(module, attr, import_path)

    # ── Module-path format ───────────────────────────────────────────────────
    if ":" in import_path:
        module_name, _, attr = import_path.partition(":")
    elif "." in import_path:
        module_name, attr = import_path.rsplit(".", 1)
    else:
        raise ValueError(
            f"Invalid manager path: '{import_path}'. "
            "Expected 'module.attr', 'module:attr', or 'file.py:attr'."
        )

    module = _import_module(module_name)
    return _get_attr(module, attr, import_path)


def main() -> None:
    # Ensure the working directory is importable before anything else.
    cwd = os.getcwd()
    if cwd not in sys.path:
        sys.path.insert(0, cwd)

    if len(sys.argv) < 2:
        print("Usage: frcli <manager_path> [command] [args...]")
        print()
        print("manager_path formats:")
        print("  main.manager              module path (splits on last dot)")
        print("  main:manager              module path (explicit colon)")
        print("  ./main.py:manager         file path  (detected by .py suffix)")
        sys.exit(1)

    manager_path = sys.argv[1]
    command_args = sys.argv[2:]

    try:
        manager = load_manager(manager_path)
    except (ImportError, AttributeError, ValueError) as exc:
        print(f"Error loading manager: {exc}", file=sys.stderr)
        sys.exit(1)

    manager.run(argv=command_args)  # type: ignore[union-attr]


if __name__ == "__main__":
    main()
