"""AdapterRegistry: validates uniqueness of transporter_id across registered adapters."""

from __future__ import annotations

from typing import Any

from framework.exceptions.http import ImproperlyConfigured
from framework.transport.adapter import TransportAdapter


class AdapterRegistry:
    """Keeps track of registered transport adapters.

    ``register(adapter)`` must be called at startup for every adapter in
    ``settings.TRANSPORTS``.  Duplicate ``transporter_id`` values raise
    ``ImproperlyConfigured`` immediately (fail at startup, not request time).
    """

    def __init__(self) -> None:
        """Initialise with an empty registry."""
        self._adapters: dict[str, TransportAdapter] = {}

    def register(self, adapter: Any) -> None:
        """Register *adapter*, validating that its ``transporter_id`` is unique.

        Raises ``ImproperlyConfigured`` if another adapter with the same
        ``transporter_id`` is already registered.
        """
        if not isinstance(adapter, TransportAdapter):
            raise ImproperlyConfigured(
                f"{adapter!r} does not satisfy the TransportAdapter protocol."
            )
        tid = adapter.transporter_id
        if tid in self._adapters:
            existing = self._adapters[tid]
            raise ImproperlyConfigured(
                f"Duplicate transporter_id '{tid}': "
                f"'{type(existing).__name__}' and '{type(adapter).__name__}' "
                "share the same ID. Each adapter must have a unique transporter_id."
            )
        self._adapters[tid] = adapter

    def get(self, transporter_id: str) -> TransportAdapter | None:
        """Return the adapter with the given *transporter_id*, or ``None``."""
        return self._adapters.get(transporter_id)

    @property
    def all(self) -> list[TransportAdapter]:
        """Return all registered adapters in registration order."""
        return list(self._adapters.values())

    def reset(self) -> None:
        """Clear all registrations (used by tests only)."""
        self._adapters = {}
