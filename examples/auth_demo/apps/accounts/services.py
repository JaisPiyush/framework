"""Password hashing utilities.

Password hashing is the **application's** responsibility — the framework
provides no hashers, validators, or make_password utilities.

This example uses argon2-cffi.  You could equally use passlib, bcrypt, or
any other library you prefer.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(plaintext: str) -> str:
    """Return an Argon2 hash of *plaintext*."""
    return _hasher.hash(plaintext)


def verify_password(plaintext: str, hashed: str) -> bool:
    """Return ``True`` if *plaintext* matches *hashed*."""
    try:
        _hasher.verify(hashed, plaintext)
        return True
    except VerifyMismatchError:
        return False
