"""override_settings context manager / decorator for temporary setting replacement."""

from __future__ import annotations

import contextvars
from collections.abc import Generator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

# ContextVar holding a stack (list) of override dicts.  Using None as sentinel so
# we don't use a mutable default, then substitute an empty list in .get().
_override_stack: contextvars.ContextVar[list[dict[str, Any]] | None] = contextvars.ContextVar(
    "_override_stack", default=None
)


def get_active_override(name: str) -> tuple[bool, Any]:
    """Return ``(found, value)`` for *name* from the active override stack.

    Searches innermost override first.  Returns ``(False, None)`` when no
    override is active for *name*.
    """
    stack = _override_stack.get() or []
    for frame in reversed(stack):
        if name in frame:
            return True, frame[name]
    return False, None


@contextmanager
def override_settings(**kwargs: Any) -> Generator[None, None, None]:
    """Context manager that temporarily replaces one or more settings values.

    Safe for concurrent async code because it uses a ``ContextVar``-based stack.
    The previous value (or absence) is restored on exit, even if an exception
    is raised inside the ``with`` block.

    Usage::

        with override_settings(DEBUG=True, SECRET_KEY="test"):
            assert settings.DEBUG is True
    """
    stack = _override_stack.get() or []
    new_stack = [*stack, kwargs]
    token = _override_stack.set(new_stack)
    try:
        yield
    finally:
        _override_stack.reset(token)


def build_overridden_namespace(base: SimpleNamespace, **kwargs: Any) -> SimpleNamespace:
    """Return a new ``SimpleNamespace`` that merges *base* with *kwargs*.

    Used internally when constructing an ephemeral settings object during
    ``override_settings`` blocks.  Does not mutate *base*.
    """
    merged = {**vars(base), **kwargs}
    return SimpleNamespace(**merged)
