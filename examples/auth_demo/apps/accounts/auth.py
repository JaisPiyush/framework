"""Custom authentication backend.

The framework provides :class:`~framework.auth.BaseAuthentication`; everything
else — token format, DB model, header parsing — is the application's choice.

This module is a **copy-paste starting template** for token-based auth.
"""

from __future__ import annotations

from starlette.requests import Request

from framework.auth import AuthenticationFailed, BaseAuthentication

from .models import Token, User


class TokenAuthentication(BaseAuthentication):
    """Bearer-token authentication.

    Recognises ``Authorization: Bearer <key>`` headers.  Returns ``None``
    for requests that don't include this header (so other backends in the
    chain still get a chance).  Raises ``AuthenticationFailed`` for
    malformed, unknown, or inactive-user tokens.
    """

    async def authenticate(
        self, request: Request
    ) -> tuple[User, Token] | None:
        header = request.headers.get("authorization", "")
        if not header.startswith("Bearer "):
            return None  # not our request — try the next backend

        token_key = header.removeprefix("Bearer ").strip()
        if not token_key:
            raise AuthenticationFailed("Empty bearer token.")

        token = await Token.filter(key=token_key).select_related("user").first()
        if token is None:
            raise AuthenticationFailed("Invalid or expired token.")

        if not token.user.is_active:
            raise AuthenticationFailed("User account is inactive.")

        return token.user, token

    def authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'
