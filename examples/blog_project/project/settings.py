"""Blog project settings."""

INSTALLED_APPS = ["apps.blog"]
DATABASES = {"default": {"url": "sqlite://blog.db"}}
ROOT_ROUTER = "project.urls.router"
TRANSPORTS = ["framework.rest.RestAdapter"]
GENERATE_SCHEMAS = True
DEBUG = True
