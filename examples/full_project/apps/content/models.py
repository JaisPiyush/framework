"""Content models for the full project example."""

from framework.orm import Model, fields


class Article(Model):
    """Simple article model for CLI demos."""

    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    body = fields.TextField()
    indexed = fields.BooleanField(default=False)

    class Meta:
        app = "content"
