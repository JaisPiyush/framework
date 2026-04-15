"""Blog application views."""

from framework.rest import ViewSet, ViewSetRouter, action
from framework.router import Router

from .models import Post
from .schemas import PostRead, PostWrite


class PostViewSet(ViewSet):
    model = Post
    read_schema = PostRead
    write_schema = PostWrite

    @action(methods=["post"], detail=True)
    async def publish(self, pk: str):  # type: ignore[override]
        post = await self.get_object()
        post.published = True
        await post.save()
        return self.serialize(post)

    @action(methods=["get"], detail=False)
    async def featured(self):  # type: ignore[override]
        qs = Post.filter(featured=True).limit(10)
        return self.serialize_many(await qs)


extras_router = Router()


@extras_router.get("/stats")
async def stats() -> dict:  # type: ignore[type-arg]
    return {"count": await Post.all().count()}


router = Router.compose(
    ViewSetRouter(PostViewSet, prefix="/posts"),
    extras_router,
)
