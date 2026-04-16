"""Root URL configuration for the auth demo."""

from __future__ import annotations

from framework.router import Router, include, path

router = Router(entries=[
    path("/auth", include("apps.accounts.views.router")),
    path("", include("apps.notes.views.router")),
])
