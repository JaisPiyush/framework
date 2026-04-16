"""URL configuration."""

from framework.router import Router, include, path

router = Router(entries=[
    path("", include("apps.content.views.router")),
])



