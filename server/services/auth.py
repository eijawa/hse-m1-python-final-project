import secrets
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.contrib.datetime import nowutc
from server.core.security.passwords import verify_password, hash_password
from server.core.security.tokens import create_access_token, decode_access_token
from server.core.settings import settings
from server.repositories.users import UsersRepository

_JWT_SETTINGS = settings.app.auth.jwt

_DUMMY_HASH = hash_password(secrets.token_urlsafe())


class AuthenticationError(Exception):
    pass


class InactiveUserError(Exception):
    pass


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UsersRepository(session)

    async def authenticate_user_by_credentials(
        self, username: str, password: str
    ) -> str:
        user = await self._users.get(username=username)

        user_password_hash = _DUMMY_HASH if not user else user.password_hash

        if not user or not verify_password(password, user_password_hash):
            raise AuthenticationError

        if not user.is_active:
            raise InactiveUserError

        user.last_login_at = nowutc()

        token = create_access_token(
            {
                "sub": username,
            },
            secret_key=_JWT_SETTINGS.secret_key,
            algorithm=_JWT_SETTINGS.algorithm,
            ttl_seconds=_JWT_SETTINGS.access_token_expiration_seconds,
        )

        await self._session.flush()

        return token

    @staticmethod
    def decode_token_payload(token: str) -> dict[str, Any]:
        return decode_access_token(
            token,
            secret_key=_JWT_SETTINGS.secret_key,
            algorithm=_JWT_SETTINGS.algorithm,
        )
