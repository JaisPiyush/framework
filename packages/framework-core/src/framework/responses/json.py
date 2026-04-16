"""JsonResponse with optional Pydantic schema validation."""

from __future__ import annotations

from typing import Any

import pydantic
from starlette.responses import JSONResponse as StarletteJSONResponse


class JsonResponse(StarletteJSONResponse):
    """JSON response with optional Pydantic model serialisation.

    If *schema* is provided, the content is validated and serialised through
    it before encoding.  If *content* is already a Pydantic model instance it
    is auto-dumped.  If it is a list of Pydantic models each element is dumped.
    Otherwise the content is passed through as-is.
    """

    def __init__(
        self,
        content: Any = None,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        schema: type[pydantic.BaseModel] | None = None,
    ) -> None:
        """Build the response, optionally running content through *schema*."""
        serialised = _serialise(content, schema)
        super().__init__(content=serialised, status_code=status_code, headers=headers)

    def render(self, content: Any) -> bytes:
        """Render the response payload natively using pydantic_core."""
        import pydantic_core
        return pydantic_core.to_json(content)


def _serialise(content: Any, schema: type[pydantic.BaseModel] | None) -> Any:
    """Serialise *content* using *schema* if provided, or auto-dump Pydantic models."""
    if schema is not None:
        validated = schema.model_validate(content, from_attributes=True)
        return validated.model_dump(mode="json")

    if isinstance(content, pydantic.BaseModel):
        return content.model_dump(mode="json")

    if isinstance(content, list) and content and isinstance(content[0], pydantic.BaseModel):
        return [item.model_dump(mode="json") if isinstance(item, pydantic.BaseModel) else item
                for item in content]

    return content
