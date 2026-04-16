"""Auth demo project settings."""

INSTALLED_APPS = ["apps.accounts", "apps.notes"]
DATABASES = {"default": {"url": "sqlite://auth_demo.db"}}
ROOT_ROUTER = "project.urls.router"
TRANSPORTS = ["framework.rest.RestAdapter"]
GENERATE_SCHEMAS = True
DEBUG = True

MIDDLEWARE = [
    "framework.auth.middleware.AuthenticationMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "apps.accounts.auth.TokenAuthentication",
]

# No global default permissions — each ViewSet opts in explicitly.
DEFAULT_PERMISSION_CLASSES = []
