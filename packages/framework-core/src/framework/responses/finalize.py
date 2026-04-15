"""finalize_response: convert raw handler return values into HTTP responses."""

from __future__ import annotations

from typing import Any

import pydantic
from starlette.responses import Response

from framework.responses.json import JsonResponse

_EMPTY_RESPONSE = Response(status_code=204, content=b"")


def finalize_response(
    value: Any,
    *,
    return_schema: type[pydantic.BaseModel] | None,
) -> Response:
    """Convert the raw return value of a handler into a ``Response``.

    Three branches:

    1. *value* is already a ``Response`` — returned as-is.
    2. *value* is ``None`` — returns 204 No Content with an empty body.
       This covers ``destroy`` actions and any handler that explicitly
       returns ``None``.
    3. Anything else — wrapped in ``JsonResponse`` with *return_schema* applied
       if provided.
    """
    if isinstance(value, Response):
        return value
    if value is None:
        return _EMPTY_RESPONSE
    return JsonResponse(content=value, schema=return_schema)
