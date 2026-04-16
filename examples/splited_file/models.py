from framework.orm import Model, fields


class Task(Model):
    """Simple task model for single-file mode."""

    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    done = fields.BooleanField(default=False)
    