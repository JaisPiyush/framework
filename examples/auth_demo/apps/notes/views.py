"""Notes ViewSet: demonstrates permission classes and self.user access."""

from __future__ import annotations

from typing import Any

from starlette.requests import Request

from framework.permissions import BasePermission, IsAuthenticated
from framework.rest import ViewSet, ViewSetRouter
from framework.validation import Schema, schema_from_model

from .models import Note

NoteRead = schema_from_model(Note, name="NoteRead", include=("id", "title", "body", "author_id"))


class NoteWrite(Schema):
    title: str
    body: str


class IsOwnerOrReadOnly(BasePermission):
    """Full access for the note's author; read-only for everyone else.

    This is a pure object-level permission: it reads ``obj.author_id`` and
    compares it to ``view.user.id``.  No framework User class involved.
    """

    message = "Only the author can modify this note."

    async def has_object_permission(
        self, request: Request, view: Any, obj: Any
    ) -> bool:
        from framework.permissions.builtins import SAFE_METHODS

        if request.method in SAFE_METHODS:
            return True
        return getattr(obj, "author_id", None) == getattr(view.user, "id", None)

router = ViewSetRouter()

@router.viewset("/notes")
class NoteViewSet(ViewSet):
    """CRUD ViewSet for notes.

    Requires authentication for all actions (``IsAuthenticated``).
    Object-level modification is restricted to the note's author
    (``IsOwnerOrReadOnly``).

    ``self.user`` is populated by ``AuthenticationMiddleware`` and is the
    authenticated User DB instance.
    """

    model = Note
    read_schema = NoteRead
    write_schema = NoteWrite
    permission_classes = (IsAuthenticated, IsOwnerOrReadOnly)

    async def get_queryset(self) -> Any:
        return Note.all()

    async def perform_create(self, validated_data: dict[str, Any]) -> Any:
        """Inject the authenticated user as author."""
        return await Note.create(**validated_data, author=self.user)



