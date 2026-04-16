
from blog.views import router as blog_router
from framework.manager import manager
from framework.router import Router
from models import Task

router = Router()





@router.get("/tasks")
async def list_tasks() -> list[dict[str, object]]:
    """Return all tasks."""
    return [{"id": t.id, "title": t.title, "done": t.done} for t in await Task.all()]

router.append(blog_router, path="/blog")


APP_CONFIG = {
    "models": ["models"],
}

settings = {
    "DEBUG": True,
    "INSTALLED_APPS": [f"{__file__}:APP_CONFIG", "blog"],
    "DATABASES": {"default": {"url": "sqlite://single_file.db"}},
    "ALLOWED_HOSTS": ["*"],
    "TRANSPORTS": ["framework.rest.RestAdapter"],
    "ROOT_ROUTER": None,
}

manager.configure(router=router, settings_src=settings)
