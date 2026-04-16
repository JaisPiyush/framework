"""ViewSet base class: DRF-style CRUD class hierarchy for framework routes.

A ViewSet declares class attributes describing its model and schemas, and
optionally overrides action methods (``list``, ``retrieve``, ``create``,
``update``, ``partial_update``, ``destroy``) or adds custom actions via
``@action``.

The :class:`~framework.rest.viewset_router.ViewSetRouter` consumes a ViewSet
class, validates that required attributes are present, and emits
:class:`~framework.router.base.RouteRecord` objects wired to per-request
ViewSet instances.

Design note on partial_update
------------------------------
``partial_update`` (PATCH) must accept a body where every field is optional.
Rather than forcing the user to write a separate partial schema, the ViewSet
generates ``_partial_write_schema`` automatically in ``__init_subclass__``
whenever ``write_schema`` is set.  The generated schema is a Pydantic model
with every field annotated as ``Optional[T]`` with ``default=None``.

This schema is what the router uses as the type annotation for the ``payload``
parameter of the ``partial_update`` closure, so the resolver sees it as a
normal Pydantic body parameter — no special-casing required.

Phase 4: Authentication & Permissions
--------------------------------------
``ViewSet.__init__`` now populates ``self.user`` and ``self.auth`` from
``request.scope``.  These are set by ``AuthenticationMiddleware`` if it is
active; otherwise ``self.user`` defaults to ``AnonymousUser()`` and
``self.auth`` to ``None``.

``check_permissions()`` iterates ``permission_classes`` (or the global
``DEFAULT_PERMISSION_CLASSES`` fallback) before each action.
``check_object_permissions(obj)`` is called inside ``get_object()`` after
the DB lookup, running object-level checks.

Permission class resolution order:
1. ``viewset_instance.permission_classes`` if non-empty.
2. ``settings.DEFAULT_PERMISSION_CLASSES`` otherwise.
"""

from __future__ import annotations

import importlib
import typing
from typing import Any, Generic, TypeVar

import pydantic
from starlette.requests import Request
from tortoise.models import Model
from tortoise.queryset import QuerySet

from framework.auth.base import BaseAuthentication
from framework.exceptions.http import NotFound, PermissionDenied
from framework.permissions.base import BasePermission


def _load_permission_class(ref: Any) -> type[BasePermission]:
    """Accept a class object or a dotted string; return the class."""
    if isinstance(ref, str):
        module_path, _, class_name = ref.rpartition(".")
        mod = importlib.import_module(module_path)
        cls: type[BasePermission] = getattr(mod, class_name)
        return cls
    result: type[BasePermission] = ref
    return result


def _make_partial_schema(
    schema: type[pydantic.BaseModel],
    name: str,
) -> type[pydantic.BaseModel]:
    """Return a variant of *schema* where every field is ``Optional`` with default ``None``."""
    annotations: dict[str, Any] = {}
    field_defs: dict[str, Any] = {}

    for field_name, field_info in schema.model_fields.items():
        ann: Any = field_info.annotation
        origin = typing.get_origin(ann)
        args = typing.get_args(ann)
        already_optional = (
            origin is typing.Union
            and type(None) in args
        )
        if not already_optional:
            ann = ann | None
        annotations[field_name] = ann
        field_defs[field_name] = (ann, pydantic.Field(default=None))

    partial_cls: type[pydantic.BaseModel] = pydantic.create_model(
        name,
        **{k: v for k, v in field_defs.items()},
    )
    return partial_cls

M = TypeVar("M", bound=Model)

class ViewSet(Generic[M]):
    """Base class for ViewSet declarations.

    Subclasses declare class-level attributes and optionally override action
    methods.  The :class:`~framework.rest.viewset_router.ViewSetRouter`
    constructs one instance per request.

    Class attributes
    ----------------
    model : type[Model] | None
        The Tortoise model this ViewSet operates on.
    queryset : QuerySet | None
        Base queryset; if ``None``, defaults to ``model.all()`` via
        :meth:`get_queryset`.
    read_schema : type[pydantic.BaseModel] | None
        Pydantic schema for serialising response data.
    write_schema : type[pydantic.BaseModel] | None
        Pydantic schema for validating request bodies.
    lookup_field : str
        Model field used to look up individual objects (default ``"pk"``).
    lookup_url_kwarg : str | None
        URL path-param name; defaults to ``lookup_field``.
    permission_classes : tuple
        Permission classes checked before each action (and object-level
        permissions checked after ``get_object()``).  Each entry is either a
        ``BasePermission`` subclass or a dotted string path to one.
        If empty, falls back to ``settings.DEFAULT_PERMISSION_CLASSES``.
    authentication_classes : tuple
        Placeholder for per-ViewSet authentication override.  Not yet
        enforced at the ViewSet level; global ``AuthenticationMiddleware``
        handles authentication.
    _partial_write_schema : type[pydantic.BaseModel] | None
        Auto-generated by ``__init_subclass__`` whenever ``write_schema`` is
        set.  All fields are ``Optional`` with ``None`` default.  Used by the
        router for PATCH body validation.

    Instance attributes (set in ``__init__``)
    ------------------------------------------
    request : Request
        The current Starlette request.
    kwargs : dict[str, Any]
        URL path parameters, set by the router closure after construction.
    user : Any
        The authenticated user from ``request.scope["user"]``.  Populated by
        ``AuthenticationMiddleware``.  Defaults to ``AnonymousUser()`` when
        middleware is absent.
    auth : Any
        The authentication context (e.g. token object) from
        ``request.scope["auth"]``.  ``None`` when no backend authenticated.
    """

    model: type[M] | None = None
    queryset: QuerySet[M] | None = None
    read_schema: type[pydantic.BaseModel] | None = None
    write_schema: type[pydantic.BaseModel] | None = None
    lookup_field: str = "pk"
    lookup_url_kwarg: str | None = None
    permission_classes: tuple[type[BasePermission], ...] = ()
    authentication_classes: tuple[type[BaseAuthentication], ...] = ()

    # Auto-generated in __init_subclass__ when write_schema is present.
    _partial_write_schema: type[pydantic.BaseModel] | None = None

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Generate ``_partial_write_schema`` when ``write_schema`` is declared."""
        super().__init_subclass__(**kwargs)
        ws = cls.__dict__.get("write_schema")
        if ws is not None and isinstance(ws, type) and issubclass(ws, pydantic.BaseModel):
            cls._partial_write_schema = _make_partial_schema(
                ws, name=f"{ws.__name__}Partial"
            )

    # ------------------------------------------------------------------
    # Per-request construction
    # ------------------------------------------------------------------

    def __init__(self, request: Request) -> None:
        """Construct per-request, storing the active *request*.

        Also populates ``self.user`` and ``self.auth`` from the request scope.
        Both are set by ``AuthenticationMiddleware``; without it, ``self.user``
        is ``AnonymousUser()`` and ``self.auth`` is ``None``.

        The router also sets ``self.kwargs`` (URL path parameters) immediately
        after construction.
        """
        from framework.auth.anonymous import AnonymousUser

        self.request: Request = request
        self.kwargs: dict[str, Any] = {}
        self.user: Any = request.scope.get("user", AnonymousUser())
        self.auth: Any = request.scope.get("auth")

    # ------------------------------------------------------------------
    # Permission helpers
    # ------------------------------------------------------------------

    def _get_permission_instances(self) -> list[BasePermission]:
        """Return instantiated permission objects for this ViewSet.

        Uses ``self.permission_classes`` when non-empty; otherwise falls back
        to ``settings.DEFAULT_PERMISSION_CLASSES``.  Each entry may be a
        class or a dotted string path.

        Gracefully returns an empty list when settings are not yet configured
        (e.g. in isolated unit tests), which is equivalent to allow-all.
        """
        classes: tuple[Any, ...] = self.permission_classes
        if not classes:
            try:
                from framework.settings import settings
                raw: list[Any] = getattr(settings, "DEFAULT_PERMISSION_CLASSES", [])
                classes = tuple(raw)
            except Exception:
                classes = ()

        return [_load_permission_class(cls)() for cls in classes]

    async def check_permissions(self) -> None:
        """Run ``has_permission`` for every permission class.

        Called by the ViewSetRouter closure *before* the action method runs.
        Raises :exc:`~framework.exceptions.http.PermissionDenied` on the first
        permission that denies access.
        """
        for perm in self._get_permission_instances():
            if not await perm.has_permission(self.request, self):
                raise PermissionDenied(perm.message)

    async def check_object_permissions(self, obj: Any) -> None:
        """Run ``has_object_permission`` for every permission class.

        Called by :meth:`get_object` *after* the DB lookup.
        Raises :exc:`~framework.exceptions.http.PermissionDenied` on the first
        permission that denies access to *obj*.
        """
        for perm in self._get_permission_instances():
            if not await perm.has_object_permission(self.request, self, obj):
                raise PermissionDenied(perm.message)

    # ------------------------------------------------------------------
    # Override hooks
    # ------------------------------------------------------------------

    async def get_queryset(self) -> QuerySet[M]:
        """Return the base queryset for this ViewSet.

        Override to filter by request context (e.g. ``self.user``).

        Raises:
            ImproperlyConfigured: if neither ``queryset`` nor ``model`` is set.
        """
        if self.queryset is not None:
            return self.queryset
        if self.model is not None:
            return self.model.all()
        from framework.exceptions.http import ImproperlyConfigured
        raise ImproperlyConfigured(
            f"{type(self).__name__}: neither 'queryset' nor 'model' is set. "
            "Define one of them to use get_queryset()."
        )

    async def get_object(self) -> M:
        """Fetch a single model instance and run object-level permission checks.

        Raises:
            NotFound: if no matching object exists.
            PermissionDenied: if object-level permissions deny access.
            ImproperlyConfigured: if ``model`` is not set.
        """
        if self.model is None:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"{type(self).__name__}: 'model' must be set to use get_object()."
            )
        kwarg_name = self.lookup_url_kwarg or self.lookup_field
        pk_value = self.kwargs.get(kwarg_name)
        qs = await self.get_queryset()
        try:
            obj = await qs.get(**{self.lookup_field: pk_value})
        except Exception as exc:
            raise NotFound(
                f"{self.model.__name__} with {self.lookup_field}={pk_value!r} not found."
            ) from exc
        await self.check_object_permissions(obj)
        return obj

    async def perform_create(self, validated_data: dict[str, Any]) -> M:
        """Create and return a model instance from *validated_data*.

        Override to add additional logic (e.g. attaching ``self.user``).
        """
        if self.model is None:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"{type(self).__name__}: 'model' must be set to use perform_create()."
            )
        return await self.model.create(**validated_data)

    async def perform_update(
        self, instance: M, validated_data: dict[str, Any]
    ) -> M:
        """Apply *validated_data* to *instance*, save, and return it."""
        await instance.update_from_dict(validated_data)
        await instance.save()
        return instance

    async def perform_destroy(self, instance: M) -> None:
        """Delete *instance* from the database."""
        await instance.delete()

    # ------------------------------------------------------------------
    # Serialisation helpers (protected)
    # ------------------------------------------------------------------

    def serialize(self, obj: M) -> dict[str, Any]:
        """Serialise a single model instance via ``read_schema``."""
        if self.read_schema is None:
            from framework.exceptions.http import ImproperlyConfigured
            raise ImproperlyConfigured(
                f"{type(self).__name__}: 'read_schema' must be set to use serialize()."
            )
        return self.read_schema.model_validate(obj, from_attributes=True).model_dump(mode="json")

    def serialize_many(self, objs: list[M]) -> list[dict[str, Any]]:
        """Serialise a list of model instances via ``read_schema``."""
        return [self.serialize(obj) for obj in objs]

    # ------------------------------------------------------------------
    # Standard CRUD actions
    # ------------------------------------------------------------------

    async def list(self) -> list[dict[str, Any]]:
        """Return all objects as a list of serialised dicts."""
        qs = await self.get_queryset()
        objs = await qs
        return self.serialize_many(list(objs))

    async def retrieve(self) -> dict[str, Any]:
        """Return a single serialised object."""
        obj = await self.get_object()
        return self.serialize(obj)

    async def create(self, payload: pydantic.BaseModel) -> dict[str, Any]:
        """Validate *payload*, create the object, and return it serialised."""
        validated_data = payload.model_dump(exclude_unset=False)
        instance = await self.perform_create(validated_data)
        return self.serialize(instance)

    async def update(self, payload: pydantic.BaseModel) -> dict[str, Any]:
        """Full replacement: validate *payload*, update the object, return serialised."""
        instance = await self.get_object()
        validated_data = payload.model_dump(exclude_unset=False)
        instance = await self.perform_update(instance, validated_data)
        return self.serialize(instance)

    async def partial_update(self, payload: pydantic.BaseModel) -> dict[str, Any]:
        """Partial update: only fields present in *payload* are applied.

        The router uses ``_partial_write_schema`` (all-optional variant of
        ``write_schema``) as the type annotation for this method's ``payload``
        parameter, so the resolver only validates fields the client actually
        sent.
        """
        instance = await self.get_object()
        # exclude_unset=True ensures only explicitly provided fields are applied.
        validated_data = payload.model_dump(exclude_unset=True, exclude_none=True)
        instance = await self.perform_update(instance, validated_data)
        return self.serialize(instance)

    async def destroy(self) -> None:
        """Delete the object; the router converts ``None`` return to 204."""
        instance = await self.get_object()
        await self.perform_destroy(instance)
