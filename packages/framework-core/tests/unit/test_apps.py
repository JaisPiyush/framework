"""Tests for framework.apps."""

import pytest
from framework.apps import AppConfig, AppRegistry
from framework.exceptions import ImproperlyConfigured


class TestAppConfig:
    def test_label_derived_from_name(self):
        config = AppConfig(name="apps.users")
        assert config.label == "users"

    def test_explicit_label(self):
        config = AppConfig(name="apps.users", label="accounts")
        assert config.label == "accounts"

    def test_single_component_name(self):
        config = AppConfig(name="users")
        assert config.label == "users"


class TestAppRegistry:
    def test_populate_simple(self):
        registry = AppRegistry()
        registry.populate(["apps.users"])
        assert "users" in registry.apps
        assert registry.apps["users"].name == "apps.users"

    def test_populate_is_idempotent(self):
        registry = AppRegistry()
        registry.populate(["apps.users"])
        registry.populate(["apps.orders"])  # second call is a no-op
        assert list(registry.apps.keys()) == ["users"]

    def test_duplicate_label_raises(self):
        registry = AppRegistry()
        with pytest.raises(ImproperlyConfigured, match="label"):
            registry.populate(["apps.users", "other.users"])

    def test_empty_installed_apps(self):
        registry = AppRegistry()
        registry.populate([])
        assert registry.apps == {}

    def test_reset(self):
        registry = AppRegistry()
        registry.populate(["apps.users"])
        registry.reset()
        assert registry.apps == {}
        # Can populate again after reset
        registry.populate(["apps.orders"])
        assert "orders" in registry.apps
