"""Per-request logging middleware."""

from __future__ import annotations

import logging
import time
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from framework.settings import settings

logger = logging.getLogger("framework.request")


def _status_level(status_code: int) -> int:
    """Map an HTTP status code to a logging level."""
    if status_code >= 500:
        return logging.ERROR
    if status_code >= 400:
        return logging.WARNING
    return logging.INFO


class RequestLoggingMiddleware:
    """Logs one line per HTTP request using the ``framework.request`` logger."""

    def __init__(self, app: ASGIApp) -> None:
        """Snapshot logging configuration at startup."""
        self.app = app
        self._exclude_paths = set(getattr(settings, "REQUEST_LOG_EXCLUDE_PATHS", []))
        self._include_query = bool(getattr(settings, "REQUEST_LOG_INCLUDE_QUERY", False))

    def _display_path(self, scope: Scope) -> str:
        """Return the path that should appear in the log line."""
        path = str(scope.get("path", "/"))
        query_string = scope.get("query_string", b"").decode("latin-1")
        if self._include_query and query_string:
            return f"{path}?{query_string}"
        return path

    def _transport_label(self, scope: Scope) -> str:
        """Return a compact transport label for logging."""
        transport: Any = scope.get("transport_tag")
        if transport is None:
            return "unknown"
        if isinstance(transport, str):
            return transport
        transporter = getattr(transport, "transporter", None)
        label = transporter or getattr(transport, "transport", "unknown")
        return str(label)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Log the request after the response completes, or on exception."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.monotonic()
        status_code = 500
        excluded = scope.get("path", "/") in self._exclude_paths

        async def send_with_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        except Exception as exc:
            if not excluded:
                duration_ms = (time.monotonic() - start) * 1000
                logger.error(
                    "%s %s \u2192 ERROR %s (%.2fms) [transport=%s]",
                    scope.get("method", "GET"),
                    self._display_path(scope),
                    type(exc).__name__,
                    duration_ms,
                    self._transport_label(scope),
                )
            raise

        if excluded:
            return

        duration_ms = (time.monotonic() - start) * 1000
        logger.log(
            _status_level(status_code),
            "%s %s \u2192 %s (%.2fms) [transport=%s]",
            scope.get("method", "GET"),
            self._display_path(scope),
            status_code,
            duration_ms,
            self._transport_label(scope),
        )
