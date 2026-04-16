"""Views for the content example app."""

from apps.content.models import Article
from framework.router import Router

router = Router()


@router.get("/content/articles")
async def list_articles() -> list[dict[str, object]]:
    """Return all articles."""
    return [
        {"id": article.id, "title": article.title, "indexed": article.indexed}
        for article in await Article.all()
    ]
