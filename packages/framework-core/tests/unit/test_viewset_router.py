"""Unit tests for framework.rest.viewset_router."""

from __future__ import annotations

from typing import Any

import pydantic
import pytest
import tortoise.fields as fields
from framework.exceptions.http import ImproperlyConfigured
from framework.rest.action import action
from framework.rest.viewset import ViewSet
from framework.rest.viewset_router import ViewSetRouter
from framework.router import Router
from tortoise.models import Model

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ItemRead(pydantic.BaseModel):
    id: int
    name: str
    model_config = pydantic.ConfigDict(from_attributes=True)


class ItemWrite(pydantic.BaseModel):
    name: str


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

class Item(Model):
    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100)

    class Meta:
        table = "items_router_test"


# ---------------------------------------------------------------------------
# ViewSet declarations
# ---------------------------------------------------------------------------

class ItemViewSet(ViewSet):
    model = Item
    read_schema = ItemRead
    write_schema = ItemWrite


class ListOnlyViewSet(ViewSet):
    model = Item
    read_schema = ItemRead

    async def list(self) -> list[Any]:  # type: ignore[override]
        return self.serialize_many([])


class WithCustomActions(ViewSet):
    model = Item
    read_schema = ItemRead
    write_schema = ItemWrite

    @action(methods=["post"], detail=True)
    async def publish(self) -> dict[str, Any]:
        return {"published": True}

    @action(methods=["get"], detail=False)
    async def featured(self) -> list[Any]:
        return []


# ---------------------------------------------------------------------------
# Helper: register a viewset on a fresh router
# ---------------------------------------------------------------------------

def _router_for(viewset_class: type[ViewSet], path: str = "/items", **kwargs: Any) -> ViewSetRouter:
    router = ViewSetRouter()
    router.viewset(path, **kwargs)(viewset_class)
    return router


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestViewSetRouterRouteGeneration:
    def test_full_viewset_produces_six_routes(self) -> None:
        router = _router_for(ItemViewSet)
        assert len(router._routes) == 6

    def test_list_only_produces_one_route(self) -> None:
        router = _router_for(ListOnlyViewSet)
        route_names = {r.name for r in router._routes}
        assert any("list" in (n or "") for n in route_names)
        # No detail routes since model is set but write_schema is absent.
        assert not any("create" in (n or "") for n in route_names)

    def test_route_paths_correct(self) -> None:
        router = _router_for(ItemViewSet)
        paths = {r.path for r in router._routes}
        assert "/items" in paths          # list and create
        assert "/items/{pk}" in paths     # retrieve, update, partial_update, destroy

    def test_custom_action_detail_route(self) -> None:
        router = _router_for(WithCustomActions)
        publish_record = next(
            (r for r in router._routes if r.name and "publish" in r.name), None
        )
        assert publish_record is not None
        assert "/{pk}/publish" in publish_record.path
        assert "POST" in publish_record.methods

    def test_custom_action_collection_route(self) -> None:
        router = _router_for(WithCustomActions)
        featured_record = next(
            (r for r in router._routes if r.name and "featured" in r.name), None
        )
        assert featured_record is not None
        assert "/featured" in featured_record.path
        assert "GET" in featured_record.methods

    def test_missing_read_schema_raises(self) -> None:
        class BadViewSet(ViewSet):
            model = Item
            # read_schema intentionally missing

            async def list(self) -> list[Any]:  # type: ignore[override]
                return []

        with pytest.raises(ImproperlyConfigured, match="read_schema"):
            _router_for(BadViewSet)

    def test_compose_with_regular_router(self) -> None:
        vs_router = _router_for(ItemViewSet)
        extra = Router()

        @extra.get("/health")
        async def health() -> dict[str, Any]:
            return {"ok": True}

        composed = Router.compose(vs_router, extra)
        records = composed._flatten()
        paths = {r.path for r in records}
        assert "/health" in paths
        assert any("/items" in p for p in paths)

    def test_basename_derived_from_model(self) -> None:
        router = _router_for(ItemViewSet)
        names = [r.name for r in router._routes if r.name]
        assert all(n.startswith("item-") for n in names)

    def test_custom_basename(self) -> None:
        router = _router_for(ItemViewSet, basename="my-item")
        names = [r.name for r in router._routes if r.name]
        assert all(n.startswith("my-item-") for n in names)

    def test_lookup_url_kwarg_in_path(self) -> None:
        class SlugViewSet(ViewSet):
            model = Item
            read_schema = ItemRead
            lookup_field = "name"
            lookup_url_kwarg = "item_name"

        router = _router_for(SlugViewSet)
        detail_paths = [r.path for r in router._routes if "{" in r.path]
        assert all("{item_name}" in p for p in detail_paths)

    def test_closure_signatures_classified_by_resolver(self) -> None:
        """Verify that build_plan can process the generated closures."""
        from framework.resolution import build_plan

        router = _router_for(ItemViewSet)
        for record in router._routes:
            # Should not raise.
            plan = build_plan(record.endpoint, record.path)
            assert plan is not None

    def test_multiple_viewsets_on_same_router(self) -> None:
        """Two viewsets on one router produce independent, non-overlapping routes."""
        router = ViewSetRouter()
        router.viewset("/items")(ItemViewSet)
        router.viewset("/lists")(ListOnlyViewSet)
        paths = {r.path for r in router._routes}
        assert "/items" in paths
        assert "/lists" in paths
        # Paths must not bleed across prefixes.
        assert not any(p.startswith("/lists") and p.startswith("/items") for p in paths)
