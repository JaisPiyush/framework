"""Dependency injection: ``Depends`` marker and resolution machinery.

Typical usage::

    from framework.di import Depends
    from typing import Annotated

    async def get_db():
        async with Session() as session:
            yield session

    async def handler(db: Annotated[Session, Depends(get_db)]):
        ...

``resolve_dependency`` is imported lazily to avoid circular imports at
module load time (the resolver imports from ``framework.resolution``, which
imports from this package's ``depends`` module).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from framework.di.depends import Depends

if TYPE_CHECKING:
    from framework.di.resolver import resolve_dependency as _resolve_dependency_type  # noqa: F401

__all__ = ["Depends", "resolve_dependency"]


def __getattr__(name: str) -> Any:
    """Lazily expose ``resolve_dependency`` to break the import cycle."""
    if name == "resolve_dependency":
        from framework.di.resolver import resolve_dependency
        return resolve_dependency
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
