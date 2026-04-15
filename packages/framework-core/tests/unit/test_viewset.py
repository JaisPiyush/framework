"""Unit tests for framework.rest.viewset."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pydantic
import pytest
import tortoise.fields as fields
from framework.exceptions.http import ImproperlyConfigured, NotFound
from framework.rest.viewset import ViewSet
from starlette.requests import Request
from tortoise import Tortoise
from tortoise.models import Model

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PostRead(pydantic.BaseModel):
    id: int
    title: str
    published: bool = False

    model_config = pydantic.ConfigDict(from_attributes=True)


class PostWrite(pydantic.BaseModel):
    title: str
    published: bool = False


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

class Post(Model):
    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    published = fields.BooleanField(default=False)

    class Meta:
        table = "posts_viewset_test"


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture()
async def db():  # type: ignore[no-untyped-def]
    await Tortoise.init(
        db_url="sqlite://:memory:",
        modules={"models": [__name__]},
    )
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


def _fake_request(**path_params: Any) -> Request:
    """Build a minimal fake Request with path_params."""
    scope: dict[str, Any] = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "query_string": b"",
        "headers": [],
        "path_params": path_params,
    }
    return Request(scope)


# ---------------------------------------------------------------------------
# ViewSet declaration tests (no DB)
# ---------------------------------------------------------------------------

class TestViewSetDeclaration:
    def test_partial_write_schema_generated(self) -> None:
        class MyViewSet(ViewSet):
            write_schema = PostWrite

        assert MyViewSet._partial_write_schema is not None
        partial = MyViewSet._partial_write_schema
        # All fields should be optional (have None as default).
        for fname, finfo in partial.model_fields.items():
            assert finfo.default is None, f"Field '{fname}' should have None default"

    def test_partial_write_schema_not_set_without_write_schema(self) -> None:
        class MyViewSet(ViewSet):
            pass

        assert MyViewSet._partial_write_schema is None

    def test_serialize_raises_without_read_schema(self) -> None:
        class MyViewSet(ViewSet):
            pass

        vs = MyViewSet(_fake_request())
        with pytest.raises(ImproperlyConfigured):
            vs.serialize(MagicMock())

    def test_serialize_uses_read_schema(self) -> None:
        class MyViewSet(ViewSet):
            read_schema = PostRead

        mock_post = MagicMock()
        mock_post.id = 1
        mock_post.title = "Test"
        mock_post.published = False

        vs = MyViewSet(_fake_request())
        result = vs.serialize(mock_post)
        assert result["title"] == "Test"

    def test_serialize_many(self) -> None:
        class MyViewSet(ViewSet):
            read_schema = PostRead

        objs = [
            MagicMock(id=1, title="A", published=False),
            MagicMock(id=2, title="B", published=True),
        ]
        vs = MyViewSet(_fake_request())
        result = vs.serialize_many(objs)
        assert len(result) == 2
        assert result[0]["title"] == "A"


# ---------------------------------------------------------------------------
# ViewSet action tests (with DB)
# ---------------------------------------------------------------------------

class FullViewSet(ViewSet):
    model = Post
    read_schema = PostRead
    write_schema = PostWrite


class TestViewSetActions:
    async def test_list_returns_all(self, db) -> None:  # type: ignore[no-untyped-def]
        await Post.create(title="Alpha")
        await Post.create(title="Beta")
        vs = FullViewSet(_fake_request())
        result = await vs.list()
        assert len(result) == 2

    async def test_retrieve_returns_single(self, db) -> None:  # type: ignore[no-untyped-def]
        post = await Post.create(title="Single")
        vs = FullViewSet(_fake_request())
        vs.kwargs = {"pk": post.pk}
        result = await vs.retrieve()
        assert result["title"] == "Single"

    async def test_retrieve_raises_not_found(self, db) -> None:  # type: ignore[no-untyped-def]
        vs = FullViewSet(_fake_request())
        vs.kwargs = {"pk": 9999}
        with pytest.raises(NotFound):
            await vs.retrieve()

    async def test_create_persists(self, db) -> None:  # type: ignore[no-untyped-def]
        payload = PostWrite(title="New Post")
        vs = FullViewSet(_fake_request())
        result = await vs.create(payload)
        assert result["title"] == "New Post"
        assert await Post.all().count() == 1

    async def test_update_replaces_fields(self, db) -> None:  # type: ignore[no-untyped-def]
        post = await Post.create(title="Old", published=False)
        payload = PostWrite(title="New", published=True)
        vs = FullViewSet(_fake_request())
        vs.kwargs = {"pk": post.pk}
        result = await vs.update(payload)
        assert result["title"] == "New"
        assert result["published"] is True

    async def test_partial_update_only_updates_sent_fields(self, db) -> None:  # type: ignore[no-untyped-def]
        post = await Post.create(title="Original", published=False)
        # Build a partial payload that only has 'published'.
        partial_cls = FullViewSet._partial_write_schema
        assert partial_cls is not None
        payload = partial_cls(published=True)
        vs = FullViewSet(_fake_request())
        vs.kwargs = {"pk": post.pk}
        result = await vs.partial_update(payload)
        assert result["published"] is True
        # title should be unchanged
        assert result["title"] == "Original"

    async def test_destroy_deletes_object(self, db) -> None:  # type: ignore[no-untyped-def]
        post = await Post.create(title="Delete Me")
        vs = FullViewSet(_fake_request())
        vs.kwargs = {"pk": post.pk}
        result = await vs.destroy()
        assert result is None
        assert await Post.all().count() == 0

    async def test_get_queryset_custom_filter(self, db) -> None:  # type: ignore[no-untyped-def]
        await Post.create(title="Published", published=True)
        await Post.create(title="Draft", published=False)

        class FilteredViewSet(ViewSet):
            model = Post
            read_schema = PostRead

            async def get_queryset(self):  # type: ignore[override]
                return Post.filter(published=True)

        vs = FilteredViewSet(_fake_request())
        result = await vs.list()
        assert len(result) == 1
        assert result[0]["title"] == "Published"
