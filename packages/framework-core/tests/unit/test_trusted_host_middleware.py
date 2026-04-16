"""Unit tests for ``framework.middleware.trusted_host``."""

from __future__ import annotations

import pytest
from framework.exceptions.http import ImproperlyConfigured
from framework.middleware.trusted_host import TrustedHostMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def ok_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a basic OK response."""
    return PlainTextResponse("ok")


def _build_client(settings_dict: dict[str, object]) -> TestClient:
    """Create an app wrapped in TrustedHostMiddleware."""
    configure_from_dict(settings_dict)
    app = Starlette(routes=[Route("/", ok_endpoint)])
    app.add_middleware(TrustedHostMiddleware)
    return TestClient(app)


def test_exact_host_accepts_matching_host() -> None:
    """Exact hosts should be accepted."""
    client = _build_client(
        {
            "DEBUG": False,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": ["example.com"],
        }
    )
    response = client.get("/", headers={"Host": "example.com"})
    assert response.status_code == 200


def test_exact_host_rejects_mismatch() -> None:
    """Mismatched hosts should be rejected."""
    client = _build_client(
        {
            "DEBUG": False,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": ["example.com"],
        }
    )
    response = client.get("/", headers={"Host": "evil.com"})
    assert response.status_code == 400
    assert response.text == "Invalid host header"


def test_subdomain_wildcard_matches_root_and_children() -> None:
    """Leading-dot patterns should match both the root and subdomains."""
    client = _build_client(
        {
            "DEBUG": False,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": [".example.com"],
        }
    )
    assert client.get("/", headers={"Host": "example.com"}).status_code == 200
    assert client.get("/", headers={"Host": "api.example.com"}).status_code == 200


def test_debug_mode_defaults_to_localhost(caplog: pytest.LogCaptureFixture) -> None:
    """Debug mode should allow localhost when ALLOWED_HOSTS is empty."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": [],
        }
    )
    response = client.get("/", headers={"Host": "localhost"})
    assert response.status_code == 200
    assert "allowing debug-mode localhost hosts" in caplog.text


def test_empty_allowed_hosts_in_production_raises() -> None:
    """Production mode should reject empty ALLOWED_HOSTS at startup."""
    configure_from_dict(
        {
            "DEBUG": False,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": [],
        }
    )
    with pytest.raises(ImproperlyConfigured):
        TrustedHostMiddleware(app=Starlette())


def test_port_is_stripped_before_matching() -> None:
    """Ports should be ignored for host matching purposes."""
    client = _build_client(
        {
            "DEBUG": False,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "ALLOWED_HOSTS": ["example.com"],
        }
    )
    response = client.get("/", headers={"Host": "example.com:8000"})
    assert response.status_code == 200
