"""Atomic transaction decorator and async context manager backed by Tortoise.

Usage as a decorator::

    @atomic
    async def create_post(title: str) -> Post:
        return await Post.create(title=title)

Usage as a context manager::

    async with atomic():
        post = await Post.create(title="Hello")

Both forms accept an optional *using* keyword to name the database connection.
"""

from __future__ import annotations

import functools
from collections.abc import AsyncGenerator, Callable, Coroutine
from contextlib import asynccontextmanager
from typing import Any, TypeVar

from tortoise.transactions import in_transaction

F = TypeVar("F", bound=Callable[..., Coroutine[Any, Any, Any]])


class _AtomicContextManager:
    """Dual-mode object: call to get a context manager, or use as a decorator.

    When called with a single callable argument it acts as a decorator.
    When called with no arguments (or only keyword args) it returns an async
    context manager.
    """

    def __init__(self, using: str = "default") -> None:
        """Initialise with the named database connection."""
        self._using = using

    @asynccontextmanager
    async def __aenter__(self) -> AsyncGenerator[None, None]:
        """Enter the transaction context."""
        async with in_transaction(self._using):
            yield

    async def __aexit__(self, *args: Any) -> None:
        """Exit is handled by the inner context manager; this is never called directly."""

    def __call__(self, func: F) -> F:
        """Wrap *func* so it executes inside a transaction."""

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            async with in_transaction(self._using):
                return await func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]


@asynccontextmanager
async def _atomic_cm(using: str) -> AsyncGenerator[None, None]:
    """Internal: the actual async context manager form."""
    async with in_transaction(using):
        yield


class _AtomicFactory:
    """Factory that supports ``atomic(using=...)`` and ``@atomic`` usage."""

    def __call__(
        self,
        func_or_using: F | str | None = None,
        *,
        using: str = "default",
    ) -> Any:
        """Return a decorator, a context manager, or wrap a function directly.

        Forms:
        - ``atomic()``                — context manager with default connection
        - ``atomic(using="other")``   — context manager with named connection
        - ``@atomic``                 — decorator with default connection
        - ``@atomic()``               — decorator factory with default connection
        - ``@atomic(using="other")``  — decorator factory with named connection
        """
        if func_or_using is None:
            # Called as atomic() or atomic(using=...) — return context manager.
            return _atomic_cm(using)
        if isinstance(func_or_using, str):
            # Called as atomic("other_db") — treat as using= positional.
            return _atomic_cm(func_or_using)
        # Called as @atomic directly (no parentheses) — wrap the function.
        func: F = func_or_using
        conn = using

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            async with in_transaction(conn):
                return await func(*args, **kwargs)

        return wrapper

    def __aenter__(self) -> Any:
        """Support ``async with atomic:`` (no-call syntax)."""
        return _atomic_cm("default").__aenter__()

    def __aexit__(self, *args: Any) -> Any:
        """Support ``async with atomic:`` (no-call syntax)."""
        return _atomic_cm("default").__aexit__(*args)


atomic = _AtomicFactory()
"""Atomic transaction decorator and async context manager.

Examples::

    # Decorator form
    @atomic
    async def do_work():
        ...

    # Decorator factory form
    @atomic()
    async def do_work():
        ...

    # Context manager form
    async with atomic():
        ...

    # Named connection
    @atomic(using="replica")
    async def do_work():
        ...
"""
