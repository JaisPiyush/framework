"""Framework exception hierarchy with semantic HTTP status mapping."""

from framework.exceptions.base import ErrorStatus, FrameworkException
from framework.exceptions.handlers import rest_exception_handler
from framework.exceptions.http import (
    AuthenticationFailed,
    Conflict,
    ImproperlyConfigured,
    MethodNotAllowed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)

__all__ = [
    "AuthenticationFailed",
    "Conflict",
    "ErrorStatus",
    "FrameworkException",
    "ImproperlyConfigured",
    "MethodNotAllowed",
    "NotAuthenticated",
    "NotFound",
    "PermissionDenied",
    "ValidationError",
    "rest_exception_handler",
]
