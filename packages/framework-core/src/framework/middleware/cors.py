"""Settings-driven CORS middleware."""

from __future__ import annotations

from starlette.middleware.cors import CORSMiddleware as StarletteCORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from framework.settings import settings


class CORSMiddleware:
    """Thin wrapper over Starlette's CORSMiddleware using framework settings."""

    def __init__(self, app: ASGIApp) -> None:
        """Snapshot CORS settings and build the inner middleware."""
        self._inner = StarletteCORSMiddleware(
            app,
            allow_origins=getattr(settings, "CORS_ALLOW_ORIGINS", []),
            allow_origin_regex=getattr(settings, "CORS_ALLOW_ORIGIN_REGEX", None),
            allow_methods=getattr(settings, "CORS_ALLOW_METHODS", ["GET"]),
            allow_headers=getattr(settings, "CORS_ALLOW_HEADERS", []),
            allow_credentials=getattr(settings, "CORS_ALLOW_CREDENTIALS", False),
            expose_headers=getattr(settings, "CORS_EXPOSE_HEADERS", []),
            max_age=getattr(settings, "CORS_MAX_AGE", 600),
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Delegate to Starlette's CORS implementation."""
        await self._inner(scope, receive, send)
