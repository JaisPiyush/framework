"""ViewSetRouter: auto-generates CRUD routes from a ViewSet class declaration.

Design
------
``ViewSetRouter`` is a ``BaseRouter`` subclass.  At construction time it walks
the ViewSet class, discovers which standard CRUD actions and ``@action``-
decorated methods are defined, and emits ``RouteRecord`` objects whose
endpoints are *closures* that:

1. Construct ``ViewSet(request)`` per request.
2. Set ``viewset.kwargs`` to ``request.path_params``.
3. Call the ViewSet action method (with body validation handled by the resolver).

Closure signature strategy (Approach A from the spec)
------------------------------------------------------
The resolver classifies handler parameters by inspecting
``inspect.signature(closure)``.  For the resolver to wire path params and body
correctly, each closure must *look like a regular function*:

- No ``self`` parameter.
- Path parameters appear with their correct names and primitive annotations.
- Body parameters appear with the correct Pydantic schema annotation.

We build this by constructing an explicit ``inspect.Signature`` for each
closure with exactly the parameters the resolver needs, then assigning it to
``closure.__signature__``.  This is the standard mechanism for teaching
``inspect.signature()`` about a wrapper's "true" interface.

Route table
-----------
Standard action → (HTTP methods, is_detail, path_suffix)

  list            GET     False   ""
  create          POST    False   ""
  retrieve        GET     True    ""
  update          PUT     True    ""
  partial_update  PATCH   True    ""
  destroy         DELETE  True    ""

Custom ``@action`` methods add rows dynamically.

Validation at __init__
-----------------------
Missing required class attributes (e.g. ``read_schema`` for ``list``) raise
``ImproperlyConfigured`` immediately, so problems surface at import/startup
time rather than on the first request.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, ClassVar

import pydantic
from starlette.requests import Request

from framework.exceptions.http import ImproperlyConfigured
from framework.rest.action import ActionMetadata
from framework.rest.viewset import ViewSet
from framework.router.base import BaseRouter, RouteRecord, _normalize

# ---------------------------------------------------------------------------
# Standard action table
# Each entry: (viewset_method_name, http_methods, is_detail, path_suffix)
# ---------------------------------------------------------------------------
_STANDARD_ACTIONS: list[tuple[str, tuple[str, ...], bool, str]] = [
    ("list", ("GET",), False, ""),
    ("create", ("POST",), False, ""),
    ("retrieve", ("GET",), True, ""),
    ("update", ("PUT",), True, ""),
    ("partial_update", ("PATCH",), True, ""),
    ("destroy", ("DELETE",), True, ""),
]

# Which attributes must be present for each standard action.
_REQUIRED_ATTRS: dict[str, list[str]] = {
    "list": ["read_schema"],
    "create": ["read_schema", "write_schema"],
    "retrieve": ["read_schema", "model"],
    "update": ["read_schema", "write_schema", "model"],
    "partial_update": ["read_schema", "write_schema", "model"],
    "destroy": ["model"],
}


def _action_is_overridden(vs_class: type[ViewSet[Any]], action_name: str) -> bool:
    """Return True if *action_name* is defined directly on *vs_class* (not inherited)."""
    # Walk the MRO but stop at ViewSet — actions defined only on ViewSet itself
    # count as NOT overridden (they are default implementations).
    for cls in vs_class.__mro__:
        if cls is ViewSet:
            break
        if action_name in cls.__dict__:
            return True
    return False


def _validate_viewset_attrs(
    vs_class: type[ViewSet[Any]],
    action_name: str,
) -> None:
    """Raise ``ImproperlyConfigured`` if required attributes are missing."""
    for attr in _REQUIRED_ATTRS.get(action_name, []):
        if getattr(vs_class, attr, None) is None:
            raise ImproperlyConfigured(
                f"{vs_class.__name__}: action '{action_name}' requires "
                f"'{attr}' to be set on the ViewSet."
            )


def _make_signature(params: list[inspect.Parameter]) -> inspect.Signature:
    """Build an ``inspect.Signature`` from a list of parameters."""
    return inspect.Signature(parameters=params, return_annotation=inspect.Parameter.empty)


_POK = inspect.Parameter.POSITIONAL_OR_KEYWORD


def _request_param() -> inspect.Parameter:
    """Return an ``inspect.Parameter`` for the Starlette ``Request`` argument."""
    return inspect.Parameter("request", _POK, annotation=Request)


def _str_param(name: str) -> inspect.Parameter:
    """Return an ``inspect.Parameter`` for a string-typed path variable."""
    return inspect.Parameter(name, _POK, annotation=str)


def _body_param(name: str, schema: type[pydantic.BaseModel]) -> inspect.Parameter:
    """Return an ``inspect.Parameter`` for a Pydantic body parameter."""
    return inspect.Parameter(name, _POK, annotation=schema)


# ---------------------------------------------------------------------------
# Closure factories
# ---------------------------------------------------------------------------

def _build_closure(
    name: str,
    qualname: str,
    sig_params: list[inspect.Parameter],
    body: Any,
) -> Callable[..., Any]:
    """Create a closure with a custom ``__signature__`` and cleared ``__annotations__``.

    The closure accepts ``**kwargs`` so it has no function-level annotations
    that could conflict with the custom ``__signature__``.  The resolver uses
    ``inspect.signature(closure)`` (which returns ``__signature__``) for
    parameter classification, and ``typing.get_type_hints()`` returns ``{}``
    for a ``**kwargs`` function — so the resolver falls back to the signature
    annotations, which ARE the correct types.

    Args:
        name: ``__name__`` for the closure.
        qualname: ``__qualname__`` for the closure.
        sig_params: Parameters for the custom ``inspect.Signature``.
        body: Async callable ``(request, **kwargs) -> Any`` that performs the work.
    """
    async def closure(**kwargs: Any) -> Any:
        return await body(**kwargs)

    closure.__name__ = name
    closure.__qualname__ = qualname
    closure.__annotations__ = {}
    closure.__signature__ = _make_signature(sig_params)  # type: ignore[attr-defined]
    return closure


def _make_list_closure(vs_class: type[ViewSet[Any]]) -> Callable[..., Any]:
    """Return a closure for the ``list`` action."""

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.list()

    return _build_closure(
        name="list",
        qualname=f"{vs_class.__name__}.list",
        sig_params=[_request_param()],
        body=body,
    )


def _make_create_closure(vs_class: type[ViewSet[Any]]) -> Callable[..., Any]:
    """Return a closure for the ``create`` action."""
    write_schema: type[pydantic.BaseModel] = vs_class.write_schema  # type: ignore[assignment]

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        payload: pydantic.BaseModel = kwargs["payload"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.create(payload)

    return _build_closure(
        name="create",
        qualname=f"{vs_class.__name__}.create",
        sig_params=[_request_param(), _body_param("payload", write_schema)],
        body=body,
    )


def _make_retrieve_closure(vs_class: type[ViewSet[Any]], lookup_kwarg: str) -> Callable[..., Any]:
    """Return a closure for the ``retrieve`` action."""

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.retrieve()

    return _build_closure(
        name="retrieve",
        qualname=f"{vs_class.__name__}.retrieve",
        sig_params=[_request_param(), _str_param(lookup_kwarg)],
        body=body,
    )


def _make_update_closure(vs_class: type[ViewSet[Any]], lookup_kwarg: str) -> Callable[..., Any]:
    """Return a closure for the ``update`` (PUT) action."""
    write_schema: type[pydantic.BaseModel] = vs_class.write_schema  # type: ignore[assignment]

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        payload: pydantic.BaseModel = kwargs["payload"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.update(payload)

    return _build_closure(
        name="update",
        qualname=f"{vs_class.__name__}.update",
        sig_params=[
            _request_param(),
            _str_param(lookup_kwarg),
            _body_param("payload", write_schema),
        ],
        body=body,
    )


def _make_partial_update_closure(
    vs_class: type[ViewSet[Any]], lookup_kwarg: str
) -> Callable[..., Any]:
    """Return a closure for the ``partial_update`` (PATCH) action.

    Uses ``_partial_write_schema`` (all-optional variant) as the body annotation
    so the resolver validates only the fields the client actually sent.
    """
    partial_schema: type[pydantic.BaseModel] = (
        vs_class._partial_write_schema  # type: ignore[assignment]
    )

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        payload: pydantic.BaseModel = kwargs["payload"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.partial_update(payload)

    return _build_closure(
        name="partial_update",
        qualname=f"{vs_class.__name__}.partial_update",
        sig_params=[
            _request_param(),
            _str_param(lookup_kwarg),
            _body_param("payload", partial_schema),
        ],
        body=body,
    )


def _make_destroy_closure(vs_class: type[ViewSet[Any]], lookup_kwarg: str) -> Callable[..., Any]:
    """Return a closure for the ``destroy`` (DELETE) action."""

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        return await vs.destroy()

    return _build_closure(
        name="destroy",
        qualname=f"{vs_class.__name__}.destroy",
        sig_params=[_request_param(), _str_param(lookup_kwarg)],
        body=body,
    )


def _make_custom_action_closure(
    vs_class: type[ViewSet[Any]],
    method_name: str,
    metadata: ActionMetadata,
    lookup_kwarg: str,
) -> Callable[..., Any]:
    """Return a closure for a ``@action``-decorated custom method.

    The closure's ``__signature__`` mirrors what the ViewSet method needs:

    - Always includes the Request parameter.
    - For detail actions: includes the lookup kwarg as a path parameter.
    - Any additional parameters from the method signature (e.g. ``payload``)
      are included with their resolved annotations.

    The closure has no function-level annotations (``__annotations__ = {}``),
    so ``typing.get_type_hints()`` returns ``{}`` and the resolver uses
    the ``__signature__`` annotations exclusively.
    """
    vs_method = getattr(vs_class, method_name)
    method_sig = inspect.signature(vs_method)

    # Resolve annotations for the ViewSet method.
    import typing
    try:
        hints = typing.get_type_hints(vs_method)
    except Exception:
        hints = dict(getattr(vs_method, "__annotations__", {}))

    # Build the closure's parameter list.
    params: list[inspect.Parameter] = [_request_param()]
    if metadata.detail:
        params.append(_str_param(lookup_kwarg))

    # Collect non-self, non-lookup parameters from the method.
    # Skip any parameter whose name matches lookup_kwarg — it is already
    # included in the signature as a path parameter above, and the ViewSet
    # reads it via self.kwargs rather than a direct argument.
    extra_param_names: list[str] = []
    for pname, param in method_sig.parameters.items():
        if pname == "self":
            continue
        if metadata.detail and pname == lookup_kwarg:
            # Already in the closure signature as a path param — don't add it
            # again, but DO forward it to the method if the method declared it.
            extra_param_names.append(pname)
            continue
        resolved_ann = hints.get(pname, param.annotation)
        params.append(param.replace(annotation=resolved_ann))
        extra_param_names.append(pname)

    # The body: forward extra kwargs to the ViewSet method.
    _extra_param_names = extra_param_names

    async def body(**kwargs: Any) -> Any:
        request: Request = kwargs["request"]
        vs = vs_class(request)
        vs.kwargs = dict(request.path_params)
        await vs.check_permissions()
        method_kwargs = {k: kwargs[k] for k in _extra_param_names if k in kwargs}
        return await getattr(vs, method_name)(**method_kwargs)

    return _build_closure(
        name=method_name,
        qualname=f"{vs_class.__name__}.{method_name}",
        sig_params=params,
        body=body,
    )


# ---------------------------------------------------------------------------
# ViewSetRouter
# ---------------------------------------------------------------------------

class ViewSetRouter(BaseRouter):
    """Router that auto-generates CRUD routes from a :class:`ViewSet` declaration.

    Mirrors DRF's ``DefaultRouter`` behaviour: introspects the ViewSet class at
    construction time and emits one :class:`~framework.router.base.RouteRecord`
    per discovered action.  The resulting router can be composed with any other
    ``BaseRouter`` instance via :meth:`~framework.router.base.BaseRouter.compose`.

    Args:
        viewset_class: The ViewSet class to generate routes for.
        prefix: URL prefix for all generated routes (e.g. ``"/posts"``).
        basename: Base name for URL route naming (e.g. ``"posts"``).  Defaults
            to a snake-cased derivative of the model or class name.

    Raises:
        ImproperlyConfigured: if required class attributes are missing for any
            discovered action.
    """

    _viewset_class_records: ClassVar[dict[str, type[ViewSet[Any]]]] = {}

    def __init__(
        self,
        viewset_class: type[ViewSet[Any]] | None = None,
        *,
        prefix: str | None = None,
        basename: str | None = None,
    ) -> None:
        """Initialise the router, optionally generating routes immediately."""
        super().__init__()
        if viewset_class is not None:
            if prefix is None:
                raise TypeError("ViewSetRouter requires 'prefix' when viewset_class is provided.")
            self._viewset_route(viewset_class, prefix, basename=basename)

    @classmethod
    def from_viewset(cls, viewset_class: type[ViewSet[Any]], **kwargs: Any) -> ViewSetRouter:
        instance = cls()
        instance._viewset_route(viewset_class, **kwargs)
        return instance

    def viewset(
        self,
        path: str,
        **kwargs: Any,
    ) -> Callable[[type[ViewSet[Any]]], type[ViewSet[Any]]]:
        """Register a ViewSet class under *path*."""

        def decorator(cls: type[ViewSet[Any]]) -> type[ViewSet[Any]]:
            self._viewset_route(cls, path, **kwargs)
            return cls

        return decorator

    def _viewset_route(
        self,
        viewset_class: type[ViewSet[Any]],
        path: str,
        *,
        basename: str | None = None,
    ) -> None:

        self._viewset_class_records[path] = viewset_class
        norm_prefix = _normalize(path)

        # Determine basename.
        if basename is not None:
            resolved_basename = basename
        elif (model_cls := getattr(viewset_class, "model", None)) is not None:
            resolved_basename = model_cls.__name__.lower()
        else:
            resolved_basename = viewset_class.__name__.lower().removesuffix("viewset")

        # Determine lookup kwarg name.
        lookup_kwarg = viewset_class.lookup_url_kwarg or viewset_class.lookup_field

        # Collect standard routes and custom action routes, then sort them so
        # that collection routes (no path variable) come BEFORE detail routes.
        # This prevents `/{pk}` from shadowing `/featured` and similar collection
        # actions in Starlette's first-match routing.
        collection_routes: list[RouteRecord] = []
        detail_routes: list[RouteRecord] = []

        # ---- Standard CRUD routes ----
        for action_name, http_methods, is_detail, _ in _STANDARD_ACTIONS:
            # Emit a route if (a) the action is overridden on the subclass, OR
            # (b) the ViewSet has the required attributes for the default implementation.
            has_override = _action_is_overridden(viewset_class, action_name)
            has_required = self._has_required_attrs(viewset_class, action_name)

            if not has_override and not has_required:
                continue

            _validate_viewset_attrs(viewset_class, action_name)

            route_path = f"{norm_prefix}/{{{lookup_kwarg}}}" if is_detail else norm_prefix

            endpoint = self._build_standard_closure(
                action_name, viewset_class, lookup_kwarg
            )

            route_name = f"{resolved_basename}-{action_name.replace('_', '-')}"
            record = RouteRecord(
                path=route_path,
                methods=http_methods,
                endpoint=endpoint,
                name=route_name,
            )
            if is_detail:
                detail_routes.append(record)
            else:
                collection_routes.append(record)

        # ---- Custom @action routes ----
        for name in dir(viewset_class):
            method = getattr(viewset_class, name, None)
            if method is None:
                continue
            metadata: ActionMetadata | None = getattr(method, "_action_metadata", None)
            if metadata is None:
                continue

            if metadata.detail:
                route_path = f"{norm_prefix}/{{{lookup_kwarg}}}/{metadata.url_path}"
            else:
                route_path = f"{norm_prefix}/{metadata.url_path}"

            closure = _make_custom_action_closure(
                viewset_class, name, metadata, lookup_kwarg
            )

            http_methods_upper = tuple(m.upper() for m in metadata.methods)
            route_name = f"{resolved_basename}-{metadata.url_name}"
            record = RouteRecord(
                path=route_path,
                methods=http_methods_upper,
                endpoint=closure,
                name=route_name,
            )
            if metadata.detail:
                detail_routes.append(record)
            else:
                # Collection custom actions go BEFORE detail routes to prevent
                # `/{pk}` from shadowing them in Starlette's first-match routing.
                collection_routes.append(record)

        # Emit collection routes first, then detail routes.
        self._routes.extend(collection_routes)
        self._routes.extend(detail_routes)

    @staticmethod
    def _has_required_attrs(vs_class: type[ViewSet[Any]], action_name: str) -> bool:
        """Return True if all required attributes for *action_name* are present."""
        for attr in _REQUIRED_ATTRS.get(action_name, []):
            if getattr(vs_class, attr, None) is None:
                return False
        return True

    @staticmethod
    def _build_standard_closure(
        action_name: str,
        vs_class: type[ViewSet[Any]],
        lookup_kwarg: str,
    ) -> Callable[..., Any]:
        """Return the appropriate closure for a standard CRUD action."""
        if action_name == "list":
            return _make_list_closure(vs_class)
        if action_name == "create":
            return _make_create_closure(vs_class)
        if action_name == "retrieve":
            return _make_retrieve_closure(vs_class, lookup_kwarg)
        if action_name == "update":
            return _make_update_closure(vs_class, lookup_kwarg)
        if action_name == "partial_update":
            return _make_partial_update_closure(vs_class, lookup_kwarg)
        if action_name == "destroy":
            return _make_destroy_closure(vs_class, lookup_kwarg)
        raise RuntimeError(f"Unknown standard action: {action_name!r}")  # pragma: no cover
