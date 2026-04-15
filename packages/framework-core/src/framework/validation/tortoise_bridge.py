"""Pydantic schema generation from Tortoise ORM models.

Provides :func:`schema_from_model` (single schema) and
:func:`schemas_from_model` (read/create/update trio) backed by Tortoise's
``pydantic_model_creator``.  Results are cached so repeated calls with
identical arguments return the same class object.
"""

from __future__ import annotations

import typing
from typing import Any, NamedTuple

import pydantic
from tortoise.contrib.pydantic import pydantic_model_creator
from tortoise.models import Model

# Module-level cache: (model, frozen-frozenset of kwargs items) → generated class.
_SCHEMA_CACHE: dict[tuple[Any, ...], type[pydantic.BaseModel]] = {}


def schema_from_model(
    model: type[Model],
    *,
    name: str | None = None,
    exclude: tuple[str, ...] = (),
    include: tuple[str, ...] | None = None,
    exclude_readonly: bool = False,
    computed: tuple[str, ...] = (),
) -> type[pydantic.BaseModel]:
    """Generate a Pydantic model from a Tortoise *model* class.

    Results are cached: identical argument combinations return the same class.

    Args:
        model: The Tortoise ORM model class.
        name: Override the generated schema class name.  Defaults to
            ``"{model.__name__}Schema"``.
        exclude: Field names to omit from the generated schema.
        include: If given, only these field names are included.
        exclude_readonly: When ``True``, fields that are read-only (e.g.
            auto-set PKs, auto timestamps) are omitted.
        computed: Names of computed properties to include.

    Returns:
        A Pydantic ``BaseModel`` subclass mirroring the Tortoise model's fields.
    """
    resolved_name = name if name is not None else f"{model.__name__}Schema"

    # Build a cache key from all identifying arguments.
    cache_key: tuple[Any, ...] = (
        model,
        resolved_name,
        exclude,
        include,
        exclude_readonly,
        computed,
    )
    if cache_key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[cache_key]

    schema = pydantic_model_creator(
        model,
        name=resolved_name,
        exclude=exclude if exclude else None,
        include=include,
        exclude_readonly=exclude_readonly,
        computed=computed if computed else None,
    )

    _SCHEMA_CACHE[cache_key] = schema
    return schema


class ModelSchemas(NamedTuple):
    """Three-schema bundle for a Tortoise model.

    Attributes:
        read: Full schema including all fields (suitable for API responses).
        create: Schema excluding auto-generated fields (PK, auto timestamps).
        update: Same as *create* but every field is optional (for PATCH).
    """

    read: type[pydantic.BaseModel]
    create: type[pydantic.BaseModel]
    update: type[pydantic.BaseModel]


# Fields that Tortoise typically auto-generates; omitted from write schemas.
_AUTO_FIELDS: tuple[str, ...] = ("id", "pk", "created_at", "updated_at", "modified_at")


def schemas_from_model(model: type[Model]) -> ModelSchemas:
    """Return a :class:`ModelSchemas` namedtuple with ``.read``, ``.create``, ``.update``.

    * **read** — all fields included.
    * **create** — auto-generated fields excluded (``id``, ``created_at``, etc.).
    * **update** — same as *create* but all fields made optional via a partial
      schema variant.

    Results are cached per model.
    """
    read = schema_from_model(model, name=f"{model.__name__}Read")
    create = schema_from_model(
        model,
        name=f"{model.__name__}Create",
        exclude=_AUTO_FIELDS,
        exclude_readonly=True,
    )
    update = _make_partial(create, name=f"{model.__name__}Update")
    return ModelSchemas(read=read, create=create, update=update)


def _make_partial(
    schema: type[pydantic.BaseModel],
    *,
    name: str,
) -> type[pydantic.BaseModel]:
    """Return a variant of *schema* where every field is optional.

    Uses a cache keyed by ``(schema, name)`` so the result is stable.
    """
    partial_key: tuple[Any, ...] = (schema, name, "_partial")
    if partial_key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[partial_key]

    # Build new field definitions with Optional type and None default.
    new_fields: dict[str, Any] = {}
    annotations: dict[str, Any] = {}
    for field_name, field_info in schema.model_fields.items():
        annotation: Any = field_info.annotation
        # Wrap in Optional if not already.
        origin = typing.get_origin(annotation)
        args = typing.get_args(annotation)
        already_optional = (
            origin is typing.Union
            and type(None) in args
        )
        if not already_optional:
            annotation = annotation | None
        annotations[field_name] = annotation
        new_fields[field_name] = pydantic.Field(default=None)

    partial_cls: type[pydantic.BaseModel] = pydantic.create_model(  # type: ignore[call-overload]
        name,
        **{k: (annotations[k], new_fields[k]) for k in annotations},
    )

    _SCHEMA_CACHE[partial_key] = partial_cls
    return partial_cls
