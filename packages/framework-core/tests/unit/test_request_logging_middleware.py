"""Unit tests for ``framework.middleware.request_logging``."""

from __future__ import annotations

import logging
import re

import pytest
from framework.middleware.request_logging import RequestLoggingMiddleware
from framework.settings import configure_from_dict
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def ok_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a successful response."""
    request.scope["transport_tag"] = "rest:test"
    return PlainTextResponse("ok")


async def missing_endpoint(request):  # type: ignore[no-untyped-def]
    """Return a 404 response."""
    request.scope["transport_tag"] = "rest:test"
    return PlainTextResponse("missing", status_code=404)


async def error_endpoint(request):  # type: ignore[no-untyped-def]
    """Raise an exception for logging tests."""
    request.scope["transport_tag"] = "rest:test"
    raise RuntimeError("boom")


def _build_client(settings_dict: dict[str, object], *, route, raise_server_exceptions: bool = True):
    """Construct a client wrapped in RequestLoggingMiddleware."""
    configure_from_dict(settings_dict)
    app = Starlette(routes=[Route("/", route)])
    app.add_middleware(RequestLoggingMiddleware)
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def test_200_logs_at_info(caplog: pytest.LogCaptureFixture) -> None:
    """Successful responses should log at INFO."""
    caplog.set_level(logging.INFO, logger="framework.request")
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=ok_endpoint,
    )
    response = client.get("/")
    assert response.status_code == 200
    assert "GET /" in caplog.text
    assert "transport=rest:test" in caplog.text
    assert caplog.records[-1].levelno == logging.INFO
    assert re.search(r"\(\d+\.\d+ms\)", caplog.text)


def test_404_logs_at_warning(caplog: pytest.LogCaptureFixture) -> None:
    """Client errors should log at WARNING."""
    caplog.set_level(logging.INFO, logger="framework.request")
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=missing_endpoint,
    )
    response = client.get("/")
    assert response.status_code == 404
    assert caplog.records[-1].levelno == logging.WARNING


def test_exception_logs_at_error_and_reraises(caplog: pytest.LogCaptureFixture) -> None:
    """Unhandled exceptions should log at ERROR and be re-raised."""
    caplog.set_level(logging.INFO, logger="framework.request")
    client = _build_client(
        {"DEBUG": True, "DATABASES": {"default": {"url": "sqlite://:memory:"}}},
        route=error_endpoint,
    )
    with pytest.raises(RuntimeError, match="boom"):
        client.get("/")
    assert caplog.records[-1].levelno == logging.ERROR
    assert "RuntimeError" in caplog.text


def test_excluded_paths_are_suppressed(caplog: pytest.LogCaptureFixture) -> None:
    """Excluded paths should not emit a log line."""
    caplog.set_level(logging.INFO, logger="framework.request")
    configure_from_dict(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "REQUEST_LOG_EXCLUDE_PATHS": ["/health"],
        }
    )
    app = Starlette(routes=[Route("/health", ok_endpoint)])
    app.add_middleware(RequestLoggingMiddleware)
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert not caplog.records


def test_query_string_can_be_logged(caplog: pytest.LogCaptureFixture) -> None:
    """Query strings should be included when enabled."""
    caplog.set_level(logging.INFO, logger="framework.request")
    client = _build_client(
        {
            "DEBUG": True,
            "DATABASES": {"default": {"url": "sqlite://:memory:"}},
            "REQUEST_LOG_INCLUDE_QUERY": True,
        },
        route=ok_endpoint,
    )
    client.get("/?page=2")
    assert "/?page=2" in caplog.text
