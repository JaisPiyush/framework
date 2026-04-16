"""Management command exceptions."""


class CommandError(Exception):
    """Raised by commands to signal a user-visible error with exit code 1."""

