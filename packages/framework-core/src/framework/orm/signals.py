"""Re-exports of Tortoise ORM signals under the framework namespace.

Import these from either ``framework.orm.signals`` or ``framework.signals``::

    from framework.orm.signals import post_save
    from framework.signals import pre_save, post_save

These are Tortoise's signal objects unmodified.  A generic non-ORM dispatcher
will be added in v0.2; for Phase 2 only the ORM-backed signals are exposed.
"""

from tortoise.signals import post_delete, post_save, pre_delete, pre_save

__all__ = ["post_delete", "post_save", "pre_delete", "pre_save"]
