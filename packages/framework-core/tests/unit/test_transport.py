"""Tests for framework.transport."""

import pytest
from framework.exceptions import ImproperlyConfigured
from framework.transport import (
    AdapterRegistry,
    TransportTag,
    get_transport_tag,
)


class TestTransportTag:
    def test_creation(self):
        tag = TransportTag(transport="rest", transporter="rest:default", metadata={})
        assert tag.transport == "rest"
        assert tag.transporter == "rest:default"

    def test_frozen_fields(self):
        tag = TransportTag(transport="rest", transporter="rest:default", metadata={})
        with pytest.raises((AttributeError, TypeError)):
            tag.transport = "grpc"  # type: ignore[misc]

    def test_metadata_default(self):
        tag = TransportTag(transport="rest", transporter="t1")
        assert tag.metadata == {}


class TestGetTransportTag:
    def test_from_dict_scope(self):
        tag = TransportTag(transport="rest", transporter="t1")
        scope = {"transport_tag": tag}
        assert get_transport_tag(scope) is tag

    def test_from_object_with_scope(self):
        tag = TransportTag(transport="rest", transporter="t1")

        class FakeRequest:
            scope: dict = {"transport_tag": tag}  # noqa: RUF012

        assert get_transport_tag(FakeRequest()) is tag

    def test_missing_tag_raises(self):
        with pytest.raises(RuntimeError, match="No TransportTag"):
            get_transport_tag({})

    def test_wrong_type_raises(self):
        with pytest.raises(RuntimeError, match="expected TransportTag"):
            get_transport_tag({"transport_tag": "not_a_tag"})

    def test_invalid_input_raises(self):
        with pytest.raises(RuntimeError, match="Cannot extract"):
            get_transport_tag(42)


class _MockAdapter:
    """Minimal adapter for registry tests."""

    name = "mock"
    transporter_id = "mock:1"

    def mount(self, router, app):  # type: ignore[override]
        pass

    def tag_request(self, scope):  # type: ignore[override]
        pass


class TestAdapterRegistry:
    def test_register_single(self):
        registry = AdapterRegistry()
        adapter = _MockAdapter()
        registry.register(adapter)
        assert registry.get("mock:1") is adapter

    def test_duplicate_raises(self):
        registry = AdapterRegistry()
        registry.register(_MockAdapter())
        with pytest.raises(ImproperlyConfigured, match="Duplicate transporter_id"):
            registry.register(_MockAdapter())

    def test_non_adapter_raises(self):
        registry = AdapterRegistry()
        with pytest.raises(ImproperlyConfigured, match="TransportAdapter protocol"):
            registry.register(object())

    def test_all_returns_list(self):
        registry = AdapterRegistry()
        registry.register(_MockAdapter())
        assert len(registry.all) == 1

    def test_reset(self):
        registry = AdapterRegistry()
        registry.register(_MockAdapter())
        registry.reset()
        assert registry.all == []
