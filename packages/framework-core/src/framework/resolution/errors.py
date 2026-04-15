"""HandlerConfigurationError: raised at build time for unresolvable handler parameters."""

from framework.exceptions.http import ImproperlyConfigured


class HandlerConfigurationError(ImproperlyConfigured):
    """Raised by ``build_plan`` when a handler parameter cannot be classified.

    Failing at startup (not request time) ensures bad handlers are caught before
    any traffic arrives.
    """
