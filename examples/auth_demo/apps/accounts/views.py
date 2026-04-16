"""Account management views: signup and login."""

from __future__ import annotations

import secrets

from framework.exceptions import Conflict
from framework.router import Router
from framework.validation import Schema

from .models import Token, User
from .services import hash_password, verify_password

router = Router()


class SignupPayload(Schema):
    username: str
    password: str


class LoginPayload(Schema):
    username: str
    password: str


@router.post("/signup")
async def signup(payload: SignupPayload) -> dict:  # type: ignore[type-arg]
    """Create a new user and return their first token."""
    if await User.filter(username=payload.username).exists():
        raise Conflict("username already taken")
    user = await User.create(
        username=payload.username,
        password_hash=hash_password(payload.password),
    )
    token = await Token.create(user=user, key=secrets.token_urlsafe(32))
    return {"id": user.id, "token": token.key}


@router.post("/login")
async def login(payload: LoginPayload) -> dict:  # type: ignore[type-arg]
    """Validate credentials and return a new token."""
    user = await User.filter(username=payload.username).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        return {"error": "invalid credentials"}, 401  # type: ignore[return-value]
    token = await Token.create(user=user, key=secrets.token_urlsafe(32))
    return {"token": token.key}
