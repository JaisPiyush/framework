"""Unit tests for framework.orm.atomic and framework.orm.signals."""

from __future__ import annotations

import pytest
import tortoise.fields as fields
from framework.orm.atomic import atomic
from framework.orm.signals import post_delete, post_save, pre_delete, pre_save
from framework.signals import post_save as signals_post_save
from tortoise import Tortoise
from tortoise.models import Model

# ---------------------------------------------------------------------------
# Model for tests
# ---------------------------------------------------------------------------

class Note(Model):
    id = fields.IntField(pk=True)
    text = fields.TextField()

    class Meta:
        table = "notes"


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture()
async def db():  # type: ignore[no-untyped-def]
    await Tortoise.init(
        db_url="sqlite://:memory:",
        modules={"models": [__name__]},
    )
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


# ---------------------------------------------------------------------------
# atomic tests
# ---------------------------------------------------------------------------

class TestAtomicDecorator:
    async def test_decorator_commits_on_success(self, db) -> None:  # type: ignore[no-untyped-def]
        @atomic
        async def create_note() -> None:
            await Note.create(text="hello")

        await create_note()
        assert await Note.all().count() == 1

    async def test_decorator_rolls_back_on_exception(self, db) -> None:  # type: ignore[no-untyped-def]
        @atomic
        async def bad_create() -> None:
            await Note.create(text="will rollback")
            raise ValueError("boom")

        with pytest.raises(ValueError):
            await bad_create()
        assert await Note.all().count() == 0

    async def test_context_manager_commits_on_success(self, db) -> None:  # type: ignore[no-untyped-def]
        async with atomic():
            await Note.create(text="from context manager")
        assert await Note.all().count() == 1

    async def test_context_manager_rolls_back_on_exception(self, db) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(RuntimeError):
            async with atomic():
                await Note.create(text="will rollback")
                raise RuntimeError("oops")
        assert await Note.all().count() == 0

    async def test_decorator_factory_form(self, db) -> None:  # type: ignore[no-untyped-def]
        @atomic()
        async def create_note() -> None:
            await Note.create(text="factory form")

        await create_note()
        assert await Note.all().count() == 1


# ---------------------------------------------------------------------------
# Signals tests
# ---------------------------------------------------------------------------

class TestSignals:
    def test_signals_importable_from_orm_signals(self) -> None:
        assert post_save is not None
        assert pre_save is not None
        assert post_delete is not None
        assert pre_delete is not None

    def test_signals_importable_from_framework_signals(self) -> None:
        assert signals_post_save is not None

    def test_orm_and_framework_signals_are_same_objects(self) -> None:
        from framework.orm.signals import post_save as orm_post_save
        from framework.signals import post_save as fw_post_save
        assert orm_post_save is fw_post_save

    async def test_post_save_receiver_fires(self, db) -> None:  # type: ignore[no-untyped-def]
        from tortoise.signals import Signals

        fired: list[str] = []

        @post_save(Note)
        async def on_note_save(sender, instance, created, using_db, update_fields) -> None:  # type: ignore[no-untyped-def]
            fired.append(instance.text)

        try:
            await Note.create(text="signal test")
            assert "signal test" in fired
        finally:
            # Clean up: remove receiver to avoid bleeding into other tests.
            listeners = Note._listeners.get(Signals.post_save, [])
            if on_note_save in listeners:
                listeners.remove(on_note_save)
