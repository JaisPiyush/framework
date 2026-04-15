"""The ``@action`` decorator for custom ViewSet methods.

Usage::

    class PostViewSet(ViewSet):
        @action(methods=["post"], detail=True)
        async def publish(self) -> dict:
            post = await self.get_object()
            post.published = True
            await post.save()
            return self.serialize(post)

        @action(methods=["get"], detail=False)
        async def featured(self) -> list:
            return self.serialize_many(await Post.filter(featured=True))

The decorator attaches an ``_action_metadata: ActionMetadata`` attribute to the
function.  The :class:`~framework.rest.viewset_router.ViewSetRouter` discovers
these at router-build time by walking the ViewSet class dictionary.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ActionMetadata:
    """Immutable metadata attached to a ViewSet method decorated with ``@action``.

    Attributes:
        methods: HTTP verbs the action accepts, lower-cased (e.g. ``("get",)``).
        detail: ``True`` for object-scoped actions; ``False`` for collection-scoped.
        url_path: The URL path segment for this action (e.g. ``"mark-as-read"``).
        url_name: The name used for reverse-URL lookup (e.g. ``"mark_as_read"``).
    """

    methods: tuple[str, ...]
    detail: bool
    url_path: str
    url_name: str


def action(
    methods: list[str],
    *,
    detail: bool,
    url_path: str | None = None,
    url_name: str | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator that marks a ViewSet method as a routable custom action.

    Args:
        methods: HTTP verbs this action responds to (case-insensitive).
        detail: ``True`` for object-scoped actions (URL: ``/{pk}/<action>/``);
            ``False`` for collection-scoped (URL: ``/<action>/``).
        url_path: Override the URL path segment.  Defaults to the method name
            with underscores converted to hyphens.
        url_name: Override the URL name.  Defaults to the method name.

    The decorated function is otherwise unchanged — it remains directly callable,
    which makes unit-testing without the full router stack straightforward.
    """
    normalised_methods = tuple(m.lower() for m in methods)

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        method_name = func.__name__
        resolved_url_path = url_path if url_path is not None else method_name.replace("_", "-")
        resolved_url_name = url_name if url_name is not None else method_name

        func._action_metadata = ActionMetadata(  # type: ignore[attr-defined]
            methods=normalised_methods,
            detail=detail,
            url_path=resolved_url_path,
            url_name=resolved_url_name,
        )
        return func

    return decorator
