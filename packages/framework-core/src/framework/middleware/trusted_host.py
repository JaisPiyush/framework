"""Host header validation middleware."""

from __future__ import annotations

import logging

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from framework.exceptions.http import ImproperlyConfigured
from framework.settings import settings

logger = logging.getLogger(__name__)

_DEBUG_LOCALHOSTS = ("localhost", "127.0.0.1", "[::1]")


def _strip_port(host: str) -> str:
    """Strip a port suffix from a Host header value."""
    if host.startswith("["):
        end = host.find("]")
        return host[: end + 1] if end != -1 else host
    if ":" in host:
        return host.split(":", 1)[0]
    return host


class TrustedHostMiddleware:
    """Enforces that the request Host header matches ``settings.ALLOWED_HOSTS``."""

    def __init__(self, app: ASGIApp) -> None:
        """Snapshot host policy at startup and validate configuration."""
        self.app = app
        allowed_hosts = [str(host).lower() for host in getattr(settings, "ALLOWED_HOSTS", [])]
        debug = bool(getattr(settings, "DEBUG", False))
        if not allowed_hosts:
            if debug:
                allowed_hosts = list(_DEBUG_LOCALHOSTS)
                logger.warning(
                    "TrustedHostMiddleware is allowing debug-mode localhost hosts; "
                    "set ALLOWED_HOSTS for production"
                )
            else:
                raise ImproperlyConfigured(
                    "ALLOWED_HOSTS must be configured when DEBUG=False."
                )
        self._allow_any = "*" in allowed_hosts
        self._allowed_hosts = tuple(allowed_hosts)

    def _is_allowed(self, host: str) -> bool:
        """Return ``True`` when *host* is accepted by the configured policy."""
        if self._allow_any:
            return True
        normalized = _strip_port(host).lower()
        for candidate in self._allowed_hosts:
            if candidate.startswith("."):
                suffix = candidate[1:]
                if normalized == suffix or normalized.endswith(f".{suffix}"):
                    return True
            elif normalized == candidate:
                return True
        return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Reject HTTP requests whose Host header is not trusted."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        host = ""
        for header_name, value in scope.get("headers", []):
            if header_name.lower() == b"host":
                host = value.decode("latin-1")
                break

        if not host or not self._is_allowed(host):
            logger.warning("Rejected request with invalid host header: %s", host or "<missing>")
            response = PlainTextResponse("Invalid host header", status_code=400)
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
