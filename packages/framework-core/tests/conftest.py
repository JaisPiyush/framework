"""Shared fixtures for framework-core tests."""

import pytest
from framework.apps.registry import app_registry
from framework.management.registry import registry
from framework.manager import manager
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


@pytest.fixture(autouse=True)
def reset_command_registry():
    """Reset the global command registry before every test."""
    registry.reset()
    yield
    registry.reset()


@pytest.fixture(autouse=True)
def reset_manager():
    """Reset the module-level manager between tests."""
    manager._reset_for_tests()
    yield
    manager._reset_for_tests()
