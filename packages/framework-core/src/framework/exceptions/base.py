"""Base exception class and error status enum for the framework."""

from enum import Enum


class ErrorStatus(Enum):
    """Semantic status codes for framework exceptions, independent of transport."""

    NOT_FOUND = "NOT_FOUND"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL = "INTERNAL"


class FrameworkException(Exception):
    """Base class for all framework exceptions.

    Subclasses set a class-level ``status`` and ``default_message``.
    The REST exception handler maps ``status`` → HTTP status code; other
    transports may map differently.
    """

    status: ErrorStatus = ErrorStatus.INTERNAL
    default_message: str = "An internal error occurred."

    def __init__(self, message: str | None = None, *, details: object = None) -> None:
        """Initialise with an optional override message and optional details payload."""
        self.message: str = message if message is not None else self.default_message
        self.details: object = details
        super().__init__(self.message)
