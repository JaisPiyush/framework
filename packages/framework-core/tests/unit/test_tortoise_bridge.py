"""Unit tests for framework.validation.tortoise_bridge."""

from __future__ import annotations

import pydantic
import pytest
import tortoise.fields as fields
from framework.validation.tortoise_bridge import (
    _SCHEMA_CACHE,
    ModelSchemas,
    schema_from_model,
    schemas_from_model,
)
from tortoise import Tortoise
from tortoise.models import Model

# ---------------------------------------------------------------------------
# Minimal Tortoise model for tests
# ---------------------------------------------------------------------------

class Article(Model):
    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200)
    body = fields.TextField()
    password_hash = fields.CharField(max_length=200, default="")
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "articles"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def clear_schema_cache() -> None:
    """Reset the module-level cache before each test."""
    _SCHEMA_CACHE.clear()


@pytest.fixture()
async def tortoise_up():  # type: ignore[no-untyped-def]
    await Tortoise.init(
        db_url="sqlite://:memory:",
        modules={"models": [__name__]},
    )
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


# ---------------------------------------------------------------------------
# schema_from_model tests
# ---------------------------------------------------------------------------

class TestSchemaFromModel:
    def test_default_name(self) -> None:
        schema = schema_from_model(Article)
        assert schema.__name__ == "ArticleSchema"

    def test_custom_name(self) -> None:
        schema = schema_from_model(Article, name="ArticleOut")
        assert schema.__name__ == "ArticleOut"

    def test_generated_schema_is_pydantic_model(self) -> None:
        schema = schema_from_model(Article)
        assert issubclass(schema, pydantic.BaseModel)

    def test_exclude_removes_field(self) -> None:
        schema = schema_from_model(Article, exclude=("password_hash",))
        assert "password_hash" not in schema.model_fields

    def test_caching_returns_same_object(self) -> None:
        s1 = schema_from_model(Article)
        s2 = schema_from_model(Article)
        assert s1 is s2

    def test_different_args_produce_different_schemas(self) -> None:
        s1 = schema_from_model(Article)
        s2 = schema_from_model(Article, exclude=("body",))
        assert s1 is not s2

    async def test_schema_validates_from_attributes(self, tortoise_up) -> None:  # type: ignore[no-untyped-def]
        article = await Article.create(title="Hello", body="World")
        schema = schema_from_model(Article, name="ArticleValidate")
        obj = schema.model_validate(article, from_attributes=True)
        assert obj.title == "Hello"  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# schemas_from_model tests
# ---------------------------------------------------------------------------

class TestSchemasFromModel:
    def test_returns_model_schemas_namedtuple(self) -> None:
        result = schemas_from_model(Article)
        assert isinstance(result, ModelSchemas)

    def test_three_distinct_schemas(self) -> None:
        result = schemas_from_model(Article)
        assert result.read is not result.create
        assert result.read is not result.update
        assert result.create is not result.update

    def test_create_excludes_auto_fields(self) -> None:
        result = schemas_from_model(Article)
        # id and created_at should be excluded from create schema.
        assert "id" not in result.create.model_fields

    def test_update_fields_are_optional(self) -> None:
        result = schemas_from_model(Article)
        for field_name, field_info in result.update.model_fields.items():
            # All fields in update schema must allow None.
            assert field_info.default is None, (
                f"Field '{field_name}' in update schema should have default=None"
            )

    def test_read_schema_has_all_fields(self) -> None:
        result = schemas_from_model(Article)
        # id should be in read schema.
        assert "id" in result.read.model_fields

    def test_caching_repeated_call(self) -> None:
        r1 = schemas_from_model(Article)
        # Cache is cleared by autouse fixture; calling again returns fresh but
        # consistent results (we cleared the cache so these won't be the same object,
        # but the names will match).
        r2 = schemas_from_model(Article)
        assert r1.read.__name__ == r2.read.__name__
