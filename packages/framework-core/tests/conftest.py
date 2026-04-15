"""Shared fixtures for framework-core tests."""

import pytest
from framework.apps.registry import app_registry
from framework.settings import settings as _settings


@pytest.fixture(autouse=True)
def reset_settings():
    """Reset global settings state before every test."""
    _settings._reset()
    yield
    _settings._reset()


@pytest.fixture(autouse=True)
def reset_app_registry():
    """Reset the app registry before every test."""
    app_registry.reset()
    yield
    app_registry.reset()
