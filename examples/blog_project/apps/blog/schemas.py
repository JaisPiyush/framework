"""Blog application schemas."""

from framework.validation import Schema, schema_from_model

from .models import Post

PostRead = schema_from_model(Post, name="PostRead")


class PostWrite(Schema):
    title: str
    body: str
    published: bool = False
    featured: bool = False
