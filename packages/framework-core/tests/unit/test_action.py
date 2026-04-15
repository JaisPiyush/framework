"""Unit tests for framework.rest.action."""

from __future__ import annotations

import pytest
from framework.rest.action import ActionMetadata, action


class TestActionDecorator:
    def test_attaches_metadata(self) -> None:
        @action(methods=["post"], detail=True)
        async def publish(self):  # type: ignore[no-untyped-def]
            pass

        assert hasattr(publish, "_action_metadata")
        meta: ActionMetadata = publish._action_metadata
        assert meta.methods == ("post",)
        assert meta.detail is True

    def test_default_url_path_converts_underscores(self) -> None:
        @action(methods=["get"], detail=False)
        async def mark_as_read(self):  # type: ignore[no-untyped-def]
            pass

        assert mark_as_read._action_metadata.url_path == "mark-as-read"

    def test_default_url_name_is_method_name(self) -> None:
        @action(methods=["get"], detail=False)
        async def mark_as_read(self):  # type: ignore[no-untyped-def]
            pass

        assert mark_as_read._action_metadata.url_name == "mark_as_read"

    def test_explicit_url_path_and_name(self) -> None:
        @action(methods=["post"], detail=True, url_path="do-thing", url_name="do_thing_alt")
        async def do_thing(self):  # type: ignore[no-untyped-def]
            pass

        meta = do_thing._action_metadata
        assert meta.url_path == "do-thing"
        assert meta.url_name == "do_thing_alt"

    def test_multiple_methods_lower_cased(self) -> None:
        @action(methods=["GET", "POST"], detail=False)
        async def multi(self):  # type: ignore[no-untyped-def]
            pass

        assert multi._action_metadata.methods == ("get", "post")

    async def test_decorated_method_still_callable(self) -> None:
        """The decorator must not break direct invocation (for unit-testing ViewSets)."""
        results: list[str] = []

        @action(methods=["post"], detail=True)
        async def my_action(self):  # type: ignore[no-untyped-def]
            results.append("called")

        await my_action(None)  # type: ignore[arg-type]
        assert results == ["called"]

    def test_metadata_is_frozen(self) -> None:
        @action(methods=["get"], detail=False)
        async def view(self):  # type: ignore[no-untyped-def]
            pass

        meta = view._action_metadata
        with pytest.raises((AttributeError, TypeError)):
            meta.detail = True  # type: ignore[misc]
