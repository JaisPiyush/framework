"""Minimal validation layer: Schema alias and framework ValidationError re-export."""

from framework.exceptions.http import ValidationError
from framework.validation.schema import Schema

__all__ = ["Schema", "ValidationError"]
