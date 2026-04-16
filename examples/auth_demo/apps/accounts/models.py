"""Application-defined User and Token models.

The framework knows nothing about these models.  They expose the attributes
that built-in permissions check via ``getattr`` (``is_authenticated``,
``is_admin``, etc.) and that is the only coupling to the framework's
permission system.
"""

from tortoise import fields
from tortoise.models import Model


class User(Model):
    """Application user.  Exposes duck-typed permission attributes."""

    id = fields.IntField(primary_key=True)
    username = fields.CharField(max_length=100, unique=True)
    password_hash = fields.CharField(max_length=300)
    is_admin = fields.BooleanField(default=False)
    is_active = fields.BooleanField(default=True)

    @property
    def is_authenticated(self) -> bool:
        """Always True for a real (non-anonymous) user."""
        return True

    class Meta:
        app = "accounts"

    def __repr__(self) -> str:
        return f"User(id={self.id}, username={self.username!r})"


class Token(Model):
    """Bearer token linked to a user."""

    id = fields.IntField(primary_key=True)
    user = fields.ForeignKeyField("accounts.User", related_name="tokens")
    key = fields.CharField(max_length=64, unique=True, index=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        app = "accounts"
