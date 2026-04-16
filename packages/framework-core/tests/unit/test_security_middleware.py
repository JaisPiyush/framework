"""Unit tests for ``framework.middleware.security``."""

from __future__ import annotations

from framework.middleware.security import SecurityMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def ok_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a plain OK response."""
    return PlainTextResponse("ok")


async def custom_frame_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a response that already sets X-Frame-Options."""
    return PlainTextResponse("ok", headers={"X-Frame-Options": "ALLOW-FROM example.com"})


def _build_client(settings_dict: dict[str, object], *, route=ok_endpoint) -> TestClient:
    """Build a Starlette test client with SecurityMiddleware applied."""
    configure_from_dict(settings_dict)
    app = Starlette(routes=[Route("/", route)])
    app.add_middleware(SecurityMiddleware)
    return TestClient(app)


def test_default_security_headers_are_applied() -> None:
    """Defaults should emit the standard response headers."""
    client = _build_client({"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
    response = client.get("/")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "same-origin"
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert response.headers["x-frame-options"] == "DENY"


def test_hsts_header_respects_seconds() -> None:
    """HSTS should be emitted when configured."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "SECURE_HSTS_SECONDS": 31_536_000,
        }
    )
    response = client.get("/")
    assert response.headers["strict-transport-security"] == "max-age=31536000"


def test_hsts_header_supports_subdomains() -> None:
    """HSTS should include the subdomain directive when enabled."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "SECURE_HSTS_SECONDS": 31_536_000,
            "SECURE_HSTS_INCLUDE_SUBDOMAINS": True,
        }
    )
    response = client.get("/")
    assert (
        response.headers["strict-transport-security"]
        == "max-age=31536000; includeSubDomains"
    )


def test_ssl_redirect_returns_https_redirect() -> None:
    """HTTP requests should redirect to HTTPS when enabled."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "SECURE_SSL_REDIRECT": True,
        }
    )
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 301
    assert response.headers["location"] == "https://testserver/"


def test_existing_headers_win() -> None:
    """Middleware should not overwrite an already-present security header."""
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=custom_frame_endpoint,
    )
    response = client.get("/")
    assert response.headers["x-frame-options"] == "ALLOW-FROM example.com"
