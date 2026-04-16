"""Unit tests for ``framework.middleware.cors``."""

from __future__ import annotations

from framework.middleware.cors import CORSMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def ok_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a basic response."""
    return PlainTextResponse("ok")


def _build_client(settings_dict: dict[str, object]) -> TestClient:
    """Create a Starlette app wrapped in framework CORS middleware."""
    configure_from_dict(settings_dict)
    app = Starlette(routes=[Route("/", ok_endpoint, methods=["GET", "OPTIONS"])])
    app.add_middleware(CORSMiddleware)
    return TestClient(app)


def test_allowed_origin_gets_header() -> None:
    """Allowed origins should receive Access-Control-Allow-Origin."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "CORS_ALLOW_ORIGINS": ["https://frontend.example.com"],
        }
    )
    response = client.get("/", headers={"Origin": "https://frontend.example.com"})
    assert response.headers["access-control-allow-origin"] == "https://frontend.example.com"


def test_disallowed_origin_does_not_get_header() -> None:
    """Disallowed origins should not receive the allow-origin header."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "CORS_ALLOW_ORIGINS": ["https://frontend.example.com"],
        }
    )
    response = client.get("/", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_preflight_reports_allowed_methods() -> None:
    """Preflight requests should include the configured methods."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "CORS_ALLOW_ORIGINS": ["https://frontend.example.com"],
            "CORS_ALLOW_METHODS": ["GET", "POST"],
        }
    )
    response = client.options(
        "/",
        headers={
            "Origin": "https://frontend.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-methods"] == "GET, POST"


def test_wildcard_origin_is_supported() -> None:
    """Wildcard origin configuration should pass through."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "CORS_ALLOW_ORIGINS": ["*"],
        }
    )
    response = client.get("/", headers={"Origin": "https://anywhere.example.com"})
    assert response.headers["access-control-allow-origin"] == "*"
