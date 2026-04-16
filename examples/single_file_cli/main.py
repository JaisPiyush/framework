"""Single-file CLI example with programmatic command registration."""

from framework.management import BaseCommand
from framework.manager import manager
from framework.orm import Model, fields
from framework.router import Router

router = Router()


class Task(Model):
    """Simple task model for single-file mode."""

    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    done = fields.BooleanField(default=False)


@router.get("/tasks")
async def list_tasks() -> list[dict[str, object]]:
    """Return all tasks."""
    return [{"id": t.id, "title": t.title, "done": t.done} for t in await Task.all()]


class CleanupCommand(BaseCommand):
    """Delete completed tasks."""

    name = "cleanup_done"
    help = "Delete completed tasks."
    requires_db = True

    async def handle(self) -> None:
        """Delete completed tasks."""
        count = await Task.filter(done=True).delete()
        self.success(f"Deleted {count} completed tasks.")


manager.register_command(CleanupCommand)

APP_CONFIG = {
    "models": [__name__],
}

settings = {
    "DEBUG": True,
    "INSTALLED_APPS": [f"{__file__}:APP_CONFIG"],
    "DATABASES": {"default": {"url": "sqlite://single_file.db"}},
    "ALLOWED_HOSTS": ["*"],
    "TRANSPORTS": ["framework.rest.RestAdapter"],
    "ROOT_ROUTER": None,
}

manager.configure(router=router, settings_src=settings)

if __name__ == "__main__":
    manager.run()
