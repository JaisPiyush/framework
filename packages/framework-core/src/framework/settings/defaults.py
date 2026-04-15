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
}
