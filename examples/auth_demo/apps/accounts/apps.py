"""Tortoise ORM app configuration for the accounts app."""

from tortoise import Tortoise

APP_CONFIG = {
    "models": ["apps.accounts.models"],
}
