"""Integration tests for the full Phase 5 middleware stack."""

from __future__ import annotations

import logging

import pytest
from framework.middleware.cors import CORSMiddleware
from framework.middleware.gzip import GZipMiddleware
from framework.middleware.request_logging import RequestLoggingMiddleware
from framework.middleware.security import SecurityMiddleware
from framework.middleware.trusted_host import TrustedHostMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def payload_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a large response and preserve any transport tag."""
    request.scope["transport_tag"] = "rest:phase5"
    return PlainTextResponse("middleware" * 200)


def _build_client() -> TestClient:
    """Build the full middleware stack in the documented order."""
    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": ["example.com"],
            "CORS_ALLOW_ORIGINS": ["https://frontend.example.com"],
            "CORS_ALLOW_METHODS": ["GET", "POST"],
            "GZIP_MINIMUM_SIZE": 100,
        }
    )
    app = Starlette(routes=[Route("/payload", payload_endpoint, methods=["GET", "OPTIONS"])])
    app.add_middleware(GZipMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(TrustedHostMiddleware)
    app.add_middleware(CORSMiddleware)
    app.add_middleware(SecurityMiddleware)
    return TestClient(app)


def test_full_stack_applies_headers_cors_gzip_and_logging(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The documented middleware stack should compose correctly."""
    caplog.set_level(logging.INFO, logger="framework.request")
    client = _build_client()
    response = client.get(
        "/payload",
        headers={
            "Host": "example.com",
            "Origin": "https://frontend.example.com",
            "Accept-Encoding": "gzip",
        },
    )
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["access-control-allow-origin"] == "https://frontend.example.com"
    assert response.headers["content-encoding"] == "gzip"
    assert response.text.startswith("middleware")
    assert "transport=rest:phase5" in caplog.text


def test_preflight_and_host_rejection() -> None:
    """Preflight should succeed for allowed origins, while bad hosts are rejected."""
    client = _build_client()
    preflight = client.options(
        "/payload",
        headers={
            "Host": "example.com",
            "Origin": "https://frontend.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-methods"] == "GET, POST"

    rejected = client.get("/payload", headers={"Host": "evil.com"})
    assert rejected.status_code == 400
