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
    # Phase 5: essential middleware defaults.
    "SECURE_HSTS_SECONDS": 0,
    "SECURE_HSTS_INCLUDE_SUBDOMAINS": False,
    "SECURE_HSTS_PRELOAD": False,
    "SECURE_CONTENT_TYPE_NOSNIFF": True,
    "SECURE_REFERRER_POLICY": "same-origin",
    "SECURE_CROSS_ORIGIN_OPENER_POLICY": "same-origin",
    "SECURE_FRAME_OPTIONS": "DENY",
    "SECURE_SSL_REDIRECT": False,
    "SECURE_SSL_REDIRECT_EXEMPT": [],
    "CORS_ALLOW_ORIGINS": [],
    "CORS_ALLOW_ORIGIN_REGEX": None,
    "CORS_ALLOW_METHODS": ["GET"],
    "CORS_ALLOW_HEADERS": [],
    "CORS_ALLOW_CREDENTIALS": False,
    "CORS_EXPOSE_HEADERS": [],
    "CORS_MAX_AGE": 600,
    "REQUEST_LOG_EXCLUDE_PATHS": [],
    "REQUEST_LOG_INCLUDE_QUERY": False,
    "GZIP_MINIMUM_SIZE": 500,
    "GZIP_COMPRESSLEVEL": 6,
    # Phase 6: explicit management command registration.
    "COMMANDS": [],
}
