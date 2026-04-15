"""Framework signals namespace.

Phase 2 exposes only ORM-backed signals (Tortoise's ``pre_save``,
``post_save``, ``pre_delete``, ``post_delete``, ``pre_init``).

A generic non-ORM ``Signal()`` dispatcher will be added in v0.2.  Until then,
all framework signal names resolve to Tortoise signal objects.

Both of these are equivalent::

    from framework.signals import post_save
    from framework.orm.signals import post_save
"""

from framework.orm.signals import post_delete, post_save, pre_delete, pre_save

__all__ = ["post_delete", "post_save", "pre_delete", "pre_save"]
