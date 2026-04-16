"""Unit tests for ``framework.middleware.gzip``."""

from __future__ import annotations

from framework.middleware.gzip import GZipMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def small_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a small body."""
    return PlainTextResponse("small")


async def large_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a compressible large body."""
    return PlainTextResponse("x" * 2_000)


def _build_client(settings_dict: dict[str, object], *, route) -> TestClient:
    """Construct a test app wrapped in gzip middleware."""
    configure_from_dict(settings_dict)
    app = Starlette(routes=[Route("/", route)])
    app.add_middleware(GZipMiddleware)
    return TestClient(app)


def test_large_response_is_gzipped() -> None:
    """Large responses should be compressed for gzip-capable clients."""
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=large_endpoint,
    )
    response = client.get("/", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    assert response.text == "x" * 2_000


def test_small_response_is_not_gzipped() -> None:
    """Responses smaller than the threshold should stay uncompressed."""
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "GZIP_MINIMUM_SIZE": 100,
        },
        route=small_endpoint,
    )
    response = client.get("/", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in response.headers


def test_response_without_gzip_accept_encoding_is_uncompressed() -> None:
    """Clients that do not ask for gzip should receive plain responses."""
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=large_endpoint,
    )
    response = client.get("/", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in response.headers
