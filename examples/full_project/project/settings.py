"""Settings for the full management-command example project."""

INSTALLED_APPS = ["apps.content"]
DATABASES = {"default": {"url": "sqlite://full_project.db"}}
ROOT_ROUTER = "project.urls.router"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
TRANSPORTS = ["framework.rest.RestAdapter"]

MIDDLEWARE = [
    "framework.middleware.security.SecurityMiddleware",
    "framework.middleware.trusted_host.TrustedHostMiddleware",
    "framework.middleware.request_logging.RequestLoggingMiddleware",
    "framework.middleware.gzip.GZipMiddleware",
]

COMMANDS = ["project.commands.cleanup.Command"]
