"""Integration tests for Phase 2: ViewSet-based blog example.

Each test corresponds to one of the 15 acceptance criteria from the spec.
All requests run in-process via httpx.ASGITransport — no real network.
"""

from __future__ import annotations

from framework.validation import Schema
from starlette.requests import Request


# Module-level schema for TestListBodyParsing (must be at module scope so
# typing.get_type_hints() can resolve it in the function annotation).
class BulkItemSchema(Schema):
    name: str


class TestBlogListCreate:
    """Acceptance criteria 3 and 4: list returns [] and POST creates a record."""

    async def test_initial_list_is_empty(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.get("/blog/posts")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_create_post_returns_id(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.post(
            "/blog/posts",
            json={"title": "Hello", "body": "World"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "id" in data
        assert data["title"] == "Hello"
        assert data["body"] == "World"


class TestBlogRetrieve:
    """Acceptance criterion 5: retrieve single post."""

    async def test_retrieve_existing_post(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "Test", "body": "Body"},
        )
        post_id = create_resp.json()["id"]

        resp = await blog_app.get(f"/blog/posts/{post_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == post_id


class TestBlogPartialUpdate:
    """Acceptance criterion 6: PATCH updates only sent fields."""

    async def test_patch_updates_only_published(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "Original", "body": "Body"},
        )
        post_id = create_resp.json()["id"]

        patch_resp = await blog_app.patch(
            f"/blog/posts/{post_id}",
            json={"published": True},
        )
        assert patch_resp.status_code == 200
        data = patch_resp.json()
        assert data["published"] is True
        assert data["title"] == "Original"  # unchanged


class TestBlogCustomActions:
    """Acceptance criteria 7 and 8: custom @action methods."""

    async def test_publish_detail_action(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "Draft", "body": "Content"},
        )
        post_id = create_resp.json()["id"]

        publish_resp = await blog_app.post(f"/blog/posts/{post_id}/publish")
        assert publish_resp.status_code == 200
        data = publish_resp.json()
        assert data["published"] is True

    async def test_featured_collection_action(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        # Create a featured post.
        await blog_app.post(
            "/blog/posts",
            json={"title": "Featured", "body": "Content", "featured": True},
        )
        # Create a non-featured post.
        await blog_app.post(
            "/blog/posts",
            json={"title": "Regular", "body": "Content", "featured": False},
        )

        resp = await blog_app.get("/blog/posts/featured")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Featured"


class TestBlogDestroy:
    """Acceptance criterion 9: DELETE returns 204."""

    async def test_delete_returns_204(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "To Delete", "body": "Bye"},
        )
        post_id = create_resp.json()["id"]

        del_resp = await blog_app.delete(f"/blog/posts/{post_id}")
        assert del_resp.status_code == 204
        assert del_resp.content == b""

    async def test_list_empty_after_delete(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "To Delete", "body": "Bye"},
        )
        post_id = create_resp.json()["id"]
        await blog_app.delete(f"/blog/posts/{post_id}")

        list_resp = await blog_app.get("/blog/posts")
        assert list_resp.json() == []


class TestBlogComposedRouter:
    """Acceptance criterion 10: composed regular router works."""

    async def test_stats_endpoint_from_composed_router(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.get("/blog/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        assert isinstance(data["count"], int)


class TestBlogErrorCases:
    """Acceptance criteria 11 and 12: 404 and 422 responses."""

    async def test_retrieve_nonexistent_returns_404(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.get("/blog/posts/999")
        assert resp.status_code == 404

    async def test_patch_nonexistent_returns_404(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.patch("/blog/posts/999", json={"published": True})
        assert resp.status_code == 404

    async def test_create_missing_required_field_returns_422(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        resp = await blog_app.post(
            "/blog/posts",
            json={"body": "missing title"},
        )
        assert resp.status_code == 422


class TestBlogFullCycle:
    """Composite test exercising the full CRUD cycle."""

    async def test_full_crud_cycle(self, blog_app) -> None:  # type: ignore[no-untyped-def]
        # Create
        create_resp = await blog_app.post(
            "/blog/posts",
            json={"title": "Cycle Post", "body": "Content"},
        )
        assert create_resp.status_code == 200
        post_id = create_resp.json()["id"]

        # List
        list_resp = await blog_app.get("/blog/posts")
        assert len(list_resp.json()) == 1

        # Retrieve
        get_resp = await blog_app.get(f"/blog/posts/{post_id}")
        assert get_resp.json()["title"] == "Cycle Post"

        # Partial update
        patch_resp = await blog_app.patch(
            f"/blog/posts/{post_id}",
            json={"published": True},
        )
        assert patch_resp.json()["published"] is True

        # Full update
        put_resp = await blog_app.put(
            f"/blog/posts/{post_id}",
            json={"title": "Updated", "body": "New Body"},
        )
        assert put_resp.status_code == 200
        assert put_resp.json()["title"] == "Updated"

        # Delete
        del_resp = await blog_app.delete(f"/blog/posts/{post_id}")
        assert del_resp.status_code == 204

        # List empty again
        final_resp = await blog_app.get("/blog/posts")
        assert final_resp.json() == []


class TestListBodyParsing:
    """Resolution extension: list[PydanticModel] body parsing."""

    async def test_bulk_create_with_list_body(self) -> None:
        """Verify that a handler with list[Schema] annotation parses a JSON array.

        BulkItemSchema is defined at module level so typing.get_type_hints() can
        resolve the annotation; locally-defined classes are not in module globals.
        """
        import httpx
        from framework.rest import RestAdapter
        from framework.router import Router
        from framework.settings import configure_from_dict
        from starlette.applications import Starlette

        router = Router()

        @router.post("/bulk")
        async def bulk_create(request: Request, items: list[BulkItemSchema]) -> list[dict]:  # type: ignore[type-arg]
            return [i.model_dump() for i in items]

        configure_from_dict({"DEBUG": True, "INSTALLED_APPS": [], "DATABASES": {"default": {"url": "sqlite://:memory:"}}})
        app = Starlette(routes=[])
        adapter = RestAdapter(transporter_id="rest:bulk-test")
        adapter.mount(router, app)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            resp = await client.post(
                "/bulk",
                json=[{"name": "alpha"}, {"name": "beta"}],
            )
            assert resp.status_code == 200
            data = resp.json()
            assert len(data) == 2
            assert data[0]["name"] == "alpha"
