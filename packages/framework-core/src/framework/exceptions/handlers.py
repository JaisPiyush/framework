"""Default REST exception handler: maps FrameworkException → JSON HTTP response."""

from starlette.responses import JSONResponse

from framework.exceptions.base import ErrorStatus, FrameworkException

_STATUS_MAP: dict[ErrorStatus, int] = {
    ErrorStatus.NOT_FOUND: 404,
    ErrorStatus.PERMISSION_DENIED: 403,
    ErrorStatus.UNAUTHENTICATED: 401,
    ErrorStatus.VALIDATION_FAILED: 422,
    ErrorStatus.METHOD_NOT_ALLOWED: 405,
    ErrorStatus.CONFLICT: 409,
    ErrorStatus.RATE_LIMITED: 429,
    ErrorStatus.INTERNAL: 500,
}


def rest_exception_handler(exc: FrameworkException) -> JSONResponse:
    """Convert a ``FrameworkException`` into a JSON HTTP response.

    The response body is ``{"error": class_name, "message": message, "details": details}``.
    Unknown ``ErrorStatus`` values map to HTTP 500.
    """
    http_code = _STATUS_MAP.get(exc.status, 500)
    body = {
        "error": type(exc).__name__,
        "message": exc.message,
        "details": exc.details,
    }
    return JSONResponse(content=body, status_code=http_code)
