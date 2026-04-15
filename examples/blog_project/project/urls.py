"""Blog project URL configuration."""

from framework.router import Router, include, path

router = Router(entries=[
    path("/blog", include("apps.blog.views.router")),
])
