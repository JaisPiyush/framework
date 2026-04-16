"""Default values for all framework settings."""

from typing import Any

DEFAULTS: dict[str, Any] = {
    "DEBUG": False,
    "INSTALLED_APPS": [],
    "MIDDLEWARE": [],
    "TRANSPORTS": ["framework.rest.RestAdapter"],
    "ROOT_ROUTER": None,
    "DATABASES": {},
    "ALLOWED_HOSTS": [],
    "SECRET_KEY": None,
    # Authentication: list of dotted paths to BaseAuthentication subclasses.
    # Empty list means all requests are treated as anonymous.
    "AUTHENTICATION_BACKENDS": [],
    # Permissions: default permission classes applied to ViewSets that do not
    # declare their own permission_classes.  Empty list means allow-all.
    "DEFAULT_PERMISSION_CLASSES": [],
}
