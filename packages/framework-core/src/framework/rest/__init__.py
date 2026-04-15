"""REST transport adapter and ViewSet routing for the framework."""

from framework.rest.action import ActionMetadata, action
from framework.rest.adapter import RestAdapter
from framework.rest.viewset import ViewSet
from framework.rest.viewset_router import ViewSetRouter

__all__ = [
    "ActionMetadata",
    "RestAdapter",
    "ViewSet",
    "ViewSetRouter",
    "action",
]
