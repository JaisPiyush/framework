"""Security response header and HTTPS redirect middleware."""

from __future__ import annotations

import re

from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from framework.settings import settings


def _header_present(headers: list[tuple[bytes, bytes]], name: bytes) -> bool:
    """Return ``True`` when *headers* already contains *name*."""
    lowered = name.lower()
    return any(existing.lower() == lowered for existing, _ in headers)


def _build_hsts_value(
    seconds: int,
    *,
    include_subdomains: bool,
    preload: bool,
) -> str:
    """Build a Strict-Transport-Security header value."""
    value = f"max-age={seconds}"
    if include_subdomains:
        value += "; includeSubDomains"
    if preload:
        value += "; preload"
    return value


class SecurityMiddleware:
    """Adds common security headers to every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        """Capture the security configuration once at startup."""
        self.app = app
        self._ssl_redirect: bool = getattr(settings, "SECURE_SSL_REDIRECT", False)
        self._ssl_redirect_exempt: tuple[re.Pattern[str], ...] = tuple(
            re.compile(pattern)
            for pattern in getattr(settings, "SECURE_SSL_REDIRECT_EXEMPT", [])
        )
        self._headers: tuple[tuple[bytes, bytes], ...] = self._build_headers()

    def _build_headers(self) -> tuple[tuple[bytes, bytes], ...]:
        """Compute the static security headers to inject."""
        headers: list[tuple[bytes, bytes]] = []
        hsts_seconds = int(getattr(settings, "SECURE_HSTS_SECONDS", 0))
        if hsts_seconds > 0:
            hsts_value = _build_hsts_value(
                hsts_seconds,
                include_subdomains=bool(
                    getattr(settings, "SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
                ),
                preload=bool(getattr(settings, "SECURE_HSTS_PRELOAD", False)),
            )
            headers.append((b"strict-transport-security", hsts_value.encode("latin-1")))
        if getattr(settings, "SECURE_CONTENT_TYPE_NOSNIFF", True):
            headers.append((b"x-content-type-options", b"nosniff"))
        referrer_policy = getattr(settings, "SECURE_REFERRER_POLICY", "same-origin")
        if referrer_policy is not None:
            headers.append((b"referrer-policy", str(referrer_policy).encode("latin-1")))
        coop = getattr(settings, "SECURE_CROSS_ORIGIN_OPENER_POLICY", "same-origin")
        if coop is not None:
            headers.append((b"cross-origin-opener-policy", str(coop).encode("latin-1")))
        frame_options = getattr(settings, "SECURE_FRAME_OPTIONS", "DENY")
        if frame_options is not None:
            headers.append((b"x-frame-options", str(frame_options).encode("latin-1")))
        return tuple(headers)

    def _is_exempt(self, path: str) -> bool:
        """Return ``True`` when *path* is excluded from SSL redirect."""
        return any(pattern.search(path) for pattern in self._ssl_redirect_exempt)

    def _redirect_url(self, scope: Scope) -> str:
        """Return the HTTPS URL corresponding to the current request."""
        host = "localhost"
        for header_name, value in scope.get("headers", []):
            if header_name.lower() == b"host":
                host = value.decode("latin-1")
                break
        path = scope.get("path", "/")
        query_string = scope.get("query_string", b"").decode("latin-1")
        if query_string:
            path = f"{path}?{query_string}"
        return f"https://{host}{path}"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle the ASGI call and inject configured headers."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if self._ssl_redirect and scope.get("scheme") == "http" and not self._is_exempt(
            scope.get("path", "/")
        ):
            response = RedirectResponse(url=self._redirect_url(scope), status_code=301)
            await response(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers = list(message.get("headers", []))
                for header_name, header_value in self._headers:
                    if not _header_present(raw_headers, header_name):
                        raw_headers.append((header_name, header_value))
                message["headers"] = raw_headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
