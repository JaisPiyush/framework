"""Tests for framework.settings."""

import pytest
from framework.exceptions import ImproperlyConfigured
from framework.settings import (
    configure_from_dict,
    configure_from_env,
    override_settings,
    settings,
)


class TestLazySettings:
    def test_raises_before_configuration(self):
        with pytest.raises(ImproperlyConfigured, match="not been configured"):
            _ = settings.DEBUG

    def test_configure_from_dict(self):
        configure_from_dict({"DEBUG": True})
        assert settings.DEBUG is True

    def test_defaults_applied(self):
        configure_from_dict({})
        assert settings.DEBUG is False
        assert settings.INSTALLED_APPS == []
        assert settings.MIDDLEWARE == []

    def test_configure_twice_raises(self):
        configure_from_dict({})
        with pytest.raises(ImproperlyConfigured, match="already been configured"):
            configure_from_dict({})

    def test_missing_attribute_raises(self):
        configure_from_dict({})
        with pytest.raises(AttributeError):
            _ = settings.NONEXISTENT_SETTING


class TestOverrideSettings:
    def test_override_replaces_value(self):
        configure_from_dict({"DEBUG": False})
        with override_settings(DEBUG=True):
            assert settings.DEBUG is True
        assert settings.DEBUG is False

    def test_override_restores_on_exception(self):
        configure_from_dict({"DEBUG": False})
        try:
            with override_settings(DEBUG=True):
                raise ValueError("boom")
        except ValueError:
            pass
        assert settings.DEBUG is False

    def test_nested_overrides(self):
        configure_from_dict({"DEBUG": False})
        with override_settings(DEBUG=True):
            with override_settings(DEBUG=False):
                assert settings.DEBUG is False
            assert settings.DEBUG is True

    def test_override_new_key(self):
        configure_from_dict({})
        with override_settings(CUSTOM_KEY="hello"):
            assert settings.CUSTOM_KEY == "hello"


class TestConfigureFromEnv:
    def test_raises_without_env_var(self, monkeypatch):
        monkeypatch.delenv("FRAMEWORK_SETTINGS_MODULE", raising=False)
        with pytest.raises(ImproperlyConfigured, match="FRAMEWORK_SETTINGS_MODULE"):
            configure_from_env()

    def test_raises_with_bad_module(self, monkeypatch):
        monkeypatch.setenv("FRAMEWORK_SETTINGS_MODULE", "nonexistent.module.settings")
        with pytest.raises(ImproperlyConfigured, match="Could not import"):
            configure_from_env()
