"""Settings-driven gzip middleware."""

from __future__ import annotations

from starlette.middleware.gzip import GZipMiddleware as StarletteGZipMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from framework.settings import settings


class GZipMiddleware:
    """Compresses responses when the client accepts gzip."""

    def __init__(self, app: ASGIApp) -> None:
        """Snapshot gzip settings and build the inner middleware."""
        self._inner = StarletteGZipMiddleware(
            app,
            minimum_size=getattr(settings, "GZIP_MINIMUM_SIZE", 500),
            compresslevel=getattr(settings, "GZIP_COMPRESSLEVEL", 6),
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Delegate to Starlette's gzip implementation."""
        await self._inner(scope, receive, send)
