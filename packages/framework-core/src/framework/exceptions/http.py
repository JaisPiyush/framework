"""Standard HTTP-shaped framework exceptions."""

from framework.exceptions.base import ErrorStatus, FrameworkException


class ImproperlyConfigured(FrameworkException):
    """Raised at startup when configuration is invalid or missing."""

    status = ErrorStatus.INTERNAL
    default_message = "Framework is improperly configured."


class NotFound(FrameworkException):
    """The requested resource does not exist."""

    status = ErrorStatus.NOT_FOUND
    default_message = "Not found."


class PermissionDenied(FrameworkException):
    """The caller does not have permission to perform this action."""

    status = ErrorStatus.PERMISSION_DENIED
    default_message = "Permission denied."


class NotAuthenticated(FrameworkException):
    """The request requires authentication."""

    status = ErrorStatus.UNAUTHENTICATED
    default_message = "Authentication required."


class ValidationError(FrameworkException):
    """Input validation failed."""

    status = ErrorStatus.VALIDATION_FAILED
    default_message = "Validation failed."


class MethodNotAllowed(FrameworkException):
    """The HTTP method is not allowed on this endpoint."""

    status = ErrorStatus.METHOD_NOT_ALLOWED
    default_message = "Method not allowed."


class Conflict(FrameworkException):
    """The request conflicts with the current state of a resource."""

    status = ErrorStatus.CONFLICT
    default_message = "Conflict."


class AuthenticationFailed(FrameworkException):
    """Authentication credentials were provided but are invalid or expired.

    Semantically distinct from ``NotAuthenticated`` (no credentials supplied):
    this exception signals that the caller *tried* to authenticate but the
    credentials were rejected (wrong token, expired session, inactive user,
    etc.).

    Both map to HTTP 401 in the REST handler.  Middleware uses this exception
    to short-circuit the authentication backend chain with a WWW-Authenticate
    header.
    """

    status = ErrorStatus.UNAUTHENTICATED
    default_message = "Authentication credentials were invalid."
