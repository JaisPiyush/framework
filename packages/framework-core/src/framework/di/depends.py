"""Depends marker class for dependency injection."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class Depends:
    """Marker that declares a parameter as a resolved dependency.

    Usage::

        async def get_db() -> AsyncSession:
            async with Session() as session:
                yield session

        async def handler(db: Annotated[AsyncSession, Depends(get_db)]):
            ...

        # Or using a default value (FastAPI-style):
        async def handler(db = Depends(get_db)):
            ...

    Args:
        dependency: The callable whose return value (or yielded value) fills
            the parameter.  May be an async function, a sync function, an async
            generator function, or a callable class.
        use_cache: When *True* (default) the dependency is resolved at most once
            per request.  The value is cached in ``request.scope['_di_cache']``
            keyed by ``id(dependency)``.  Set to *False* to force re-execution
            on every resolution (useful for side-effect dependencies).
    """

    __slots__ = ("dependency", "use_cache")

    def __init__(
        self,
        dependency: Callable[..., Any],
        *,
        use_cache: bool = True,
    ) -> None:
        """Initialise the marker; does not execute *dependency*."""
        self.dependency: Callable[..., Any] = dependency
        self.use_cache: bool = use_cache

    def __repr__(self) -> str:
        return f"Depends({self.dependency!r}, use_cache={self.use_cache!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Depends):
            return NotImplemented
        return self.dependency is other.dependency and self.use_cache == other.use_cache

    def __hash__(self) -> int:
        return hash((id(self.dependency), self.use_cache))
