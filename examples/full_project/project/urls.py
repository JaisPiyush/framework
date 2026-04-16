"""Router for the full project example."""

from framework.router import Router

router = Router()


@router.get("/articles")
async def list_articles() -> dict[str, bool]:
    """Return a simple health payload for the example app."""
    return {"ok": True}
