"""finalize_response: convert raw handler return values into HTTP responses."""

from __future__ import annotations

from typing import Any

import pydantic
from starlette.responses import Response

from framework.responses.json import JsonResponse


def finalize_response(
    value: Any,
    *,
    return_schema: type[pydantic.BaseModel] | None,
) -> Response:
    """Convert the raw return value of a handler into a ``Response``.

    Two branches:

    1. *value* is already a ``Response`` — returned as-is.
    2. Anything else — wrapped in ``JsonResponse`` with *return_schema* applied
       if provided.
    """
    if isinstance(value, Response):
        return value
    return JsonResponse(content=value, schema=return_schema)
