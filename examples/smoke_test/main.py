"""Phase 1 smoke test: demonstrates end-to-end HTTP → handler → response flow."""

from framework.manager import manager
from framework.router import Router
from framework.validation import Schema

router = Router()


class EchoIn(Schema):
    """Input schema for the /echo endpoint."""

    message: str


class EchoOut(Schema):
    """Output schema for the /echo endpoint."""

    message: str
    length: int


@router.post("/echo")
async def echo(payload: EchoIn) -> EchoOut:
    """Echo back the message with its length."""
    return EchoOut(message=payload.message, length=len(payload.message))


@router.get("/health")
async def health() -> dict:  # type: ignore[type-arg]
    """Return a simple health-check payload."""
    return {"status": "ok"}


@router.get("/items/{item_id}")
async def get_item(item_id: int) -> dict:  # type: ignore[type-arg]
    """Return the item ID and its square."""
    return {"item_id": item_id, "squared": item_id * item_id}


settings = {
    "DEBUG": True,
    "INSTALLED_APPS": ["__main__"],
    "DATABASES": {"default": {"url": "sqlite://:memory:"}},
}

if __name__ == "__main__":
    manager.run(router=router, settings=settings)
