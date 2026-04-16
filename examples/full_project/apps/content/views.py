"""Views for the content example app."""

from framework.router import Router

from apps.content.models import Article

router = Router()


@router.get("/content")
async def list_articles() -> list[dict[str, object]]:
    """Return all articles."""
    return [
        {"id": article.id, "title": article.title, "indexed": article.indexed}
        for article in await Article.all()
    ]
