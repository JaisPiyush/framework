"""Integration test fixtures for Phase 2 ViewSet tests."""

from __future__ import annotations

from typing import Any

import httpx

# ---------------------------------------------------------------------------
# Minimal blog models / schemas / viewsets (defined here, not from the example,
# to avoid import side effects and to keep the test self-contained).
# ---------------------------------------------------------------------------
import pytest
import tortoise.fields as fields
from framework.rest import RestAdapter, ViewSet, ViewSetRouter, action
from framework.router import Router, path
from framework.settings import configure_from_dict
from framework.validation import Schema, schema_from_model
from starlette.applications import Starlette
from tortoise import Tortoise
from tortoise.models import Model


class BlogPost(Model):
    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    body = fields.TextField()
    published = fields.BooleanField(default=False)
    featured = fields.BooleanField(default=False)

    class Meta:
        table = "blog_posts"


BlogPostRead = schema_from_model(BlogPost, name="BlogPostRead")


class BlogPostWrite(Schema):
    title: str
    body: str
    published: bool = False
    featured: bool = False


class BlogPostViewSet(ViewSet):
    model = BlogPost
    read_schema = BlogPostRead
    write_schema = BlogPostWrite

    @action(methods=["post"], detail=True)
    async def publish(self) -> dict[str, Any]:
        post = await self.get_object()
        post.published = True
        await post.save()
        return self.serialize(post)

    @action(methods=["get"], detail=False)
    async def featured(self) -> list[Any]:
        qs = BlogPost.filter(featured=True).limit(10)
        return self.serialize_many(await qs)


extra_router = Router()


@extra_router.get("/stats")
async def blog_stats() -> dict[str, Any]:
    return {"count": await BlogPost.all().count()}


blog_router = Router.compose(
    ViewSetRouter(BlogPostViewSet, prefix="/posts"),
    extra_router,
)

# Top-level router with /blog prefix
root_router = Router(entries=[
    path("/blog", blog_router),
])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
async def blog_app() -> httpx.AsyncClient:  # type: ignore[misc]
    """Spin up a full Starlette ASGI app with the blog ViewSet, return async client."""
    configure_from_dict({
        "DEBUG": True,
        "INSTALLED_APPS": [],
        "DATABASES": {"default": {"url": "sqlite://:memory:"}},
    })

    await Tortoise.init(
        db_url="sqlite://:memory:",
        modules={"models": [__name__]},
    )
    await Tortoise.generate_schemas()

    starlette_app = Starlette(routes=[])
    adapter = RestAdapter(transporter_id="rest:integration-test")
    adapter.mount(root_router, starlette_app)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=starlette_app),
        base_url="http://test",
    ) as client:
        yield client

    await Tortoise.close_connections()
