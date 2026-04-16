"""Note model linked to a User author."""

from __future__ import annotations

from tortoise import fields
from tortoise.models import Model


class Note(Model):
    """A text note owned by a user."""

    id = fields.IntField(primary_key=True)
    title = fields.CharField(max_length=200)
    body = fields.TextField()
    author = fields.ForeignKeyField("accounts.User", related_name="notes")

    class Meta:
        app = "notes"

    def __repr__(self) -> str:
        return f"Note(id={self.id}, title={self.title!r})"
