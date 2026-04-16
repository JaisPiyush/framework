"""Auth demo project settings."""

INSTALLED_APPS = ["apps.accounts", "apps.notes"]
DATABASES = {"default": {"url": "sqlite://auth_demo.db"}}
ROOT_ROUTER = "project.urls.router"
TRANSPORTS = ["framework.rest.RestAdapter"]
GENERATE_SCHEMAS = True
DEBUG = True

MIDDLEWARE = [
    "framework.middleware.security.SecurityMiddleware",
    "framework.middleware.cors.CORSMiddleware",
    "framework.middleware.trusted_host.TrustedHostMiddleware",
    "framework.middleware.request_logging.RequestLoggingMiddleware",
    "framework.middleware.gzip.GZipMiddleware",
    "framework.auth.middleware.AuthenticationMiddleware",
]

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

AUTHENTICATION_BACKENDS = [
    "apps.accounts.auth.TokenAuthentication",
]

# No global default permissions — each ViewSet opts in explicitly.
DEFAULT_PERMISSION_CLASSES = []
