import hashlib
import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.contrib.datetime import nowutc
from server.core.security.passwords import hash_password, verify_password
from server.core.security.tokens import create_access_token, decode_access_token
from server.core.settings import settings
from server.models.tokens import RefreshTokenModel
from server.models.users import UserModel
from server.repositories.tokens import TokensRepository
from server.repositories.users import UsersRepository

_JWT_SETTINGS = settings.app.auth.jwt

_DUMMY_HASH = hash_password(secrets.token_urlsafe())


class AuthenticationError(Exception):
    pass


class InactiveUserError(Exception):
    pass


# Отдельная функция для хэша токена, тк Argon2 тут не подходит
def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UsersRepository(session)
        self._tokens = TokensRepository(session)

    async def _make_tokens(self, user: UserModel | None = None) -> tuple[str, str]:
        access_token = create_access_token(
            {
                "sub": user.username,
            },
            secret_key=_JWT_SETTINGS.secret_key,
            algorithm=_JWT_SETTINGS.algorithm,
            ttl_seconds=_JWT_SETTINGS.access_token_expiration_seconds,
        )

        refresh_token = secrets.token_urlsafe(32)

        self._session.add(
            RefreshTokenModel(
                user_id=user.user_id,
                token_hash=_hash(refresh_token),
                expires_at=nowutc()
                + timedelta(seconds=_JWT_SETTINGS.refresh_token_expiration_seconds),
            )
        )

        await self._session.flush()

        return access_token, refresh_token

    async def authenticate_user_by_credentials(
        self, username: str, password: str
    ) -> tuple[str, str]:
        user = await self._users.get(username=username)

        user_password_hash = _DUMMY_HASH if not user else user.password_hash

        if not user or not verify_password(password, user_password_hash):
            raise AuthenticationError

        if not user.is_active:
            raise InactiveUserError

        user.last_login_at = nowutc()

        return await self._make_tokens(user)

    @staticmethod
    def decode_token_payload(token: str) -> dict[str, Any]:
        return decode_access_token(
            token,
            secret_key=_JWT_SETTINGS.secret_key,
            algorithm=_JWT_SETTINGS.algorithm,
        )

    async def revoke_refresh_token(self, refresh_token: RefreshTokenModel | str) -> None:
        if isinstance(refresh_token, str):
            refresh_token = await self._tokens.get(token_hash=_hash(refresh_token))

        refresh_token.revoked_at = nowutc()

        await self._session.flush()

    async def refresh_access_token(self, refresh_token: str) -> tuple[str, str]:
        token = await self._tokens.get_with_user_for_update(
            token_hash=_hash(refresh_token)
        )

        if token is None:
            raise AuthenticationError

        if token.revoked_at is not None:
            await self._tokens.revoke_all(user_id=token.user_id)
            await self._session.commit()
            raise AuthenticationError

        if token.expires_at <= nowutc() or not token.user.is_active:
            raise AuthenticationError

        token.revoked_at = nowutc()

        return await self._make_tokens(token.user)

    async def revoke_all_refresh_tokens(self, user: UserModel) -> None:
        await self._tokens.revoke_all(user_id=user.user_id)

    async def change_password(
        self, user: UserModel, *, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError

        user.password_hash = hash_password(new_password)
        user.modified_at = nowutc()

        # Смена пароля завершает все сессии: украденный refresh-токен больше не работает
        await self._tokens.revoke_all(user_id=user.user_id)
        await self._session.flush()
