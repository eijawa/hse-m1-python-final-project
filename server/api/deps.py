from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Security
from fastapi.security import SecurityScopes
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN

from server.core.db import Session
from server.core.security.permissions import Permissions
from server.core.security.scheme import optional_security_scheme, security_scheme
from server.models.users import UserModel
from server.repositories.users import UsersRepository
from server.services.auth import AuthService


class PostgresDBDep:
    @asynccontextmanager
    async def connection(self) -> AsyncIterator[AsyncSession]:
        async with Session() as session, session.begin():
            yield session

    async def __call__(self) -> AsyncIterator[AsyncSession]:
        async with self.connection() as conn:
            yield conn


postgres = PostgresDBDep()


async def _authenticate(
    token: str, session: AsyncSession, unauthorized_error: HTTPException
) -> UserModel:
    """Токен → активный пользователь с ролями и правами."""
    try:
        payload = AuthService.decode_token_payload(token)
    except InvalidTokenError:
        # Обнуляем родителя ошибки, чтобы избежать утечки трейса
        raise unauthorized_error from None

    user = await UsersRepository(session).get_with_roles(username=payload["sub"])
    if user is None:
        raise unauthorized_error

    if not user.is_active:
        raise HTTPException(status_code=HTTP_403_FORBIDDEN)

    return user


async def get_current_user(
    security_scopes: SecurityScopes,
    token: Annotated[str, Depends(security_scheme)],
    session: Annotated[AsyncSession, Depends(postgres)],
) -> UserModel:
    authenticate = (
        f'Bearer scope="{security_scopes.scope_str}"'
        if security_scopes.scopes
        else "Bearer"
    )
    unauthorized_error = HTTPException(
        status_code=HTTP_401_UNAUTHORIZED,
        detail="Авторизация завершилась с ошибкой",
        headers={"WWW-Authenticate": authenticate},
    )

    user = await _authenticate(token, session, unauthorized_error)

    if not set(security_scopes.scopes) <= user.permission_codes:
        raise HTTPException(
            status_code=HTTP_403_FORBIDDEN,
            detail="Недостаточно прав",
            headers={"WWW-Authenticate": authenticate},
        )

    return user


async def get_optional_user(
    token: Annotated[str | None, Depends(optional_security_scheme)],
    session: Annotated[AsyncSession, Depends(postgres)],
) -> UserModel | None:
    """Пользователь, если передан токен, иначе None.

    Неверный токен даёт 401, а не анонимный доступ: клиент должен узнать, что токен не работает.
    """
    if token is None:
        return None

    unauthorized_error = HTTPException(
        status_code=HTTP_401_UNAUTHORIZED,
        detail="Авторизация завершилась с ошибкой",
        headers={"WWW-Authenticate": "Bearer"},
    )

    return await _authenticate(token, session, unauthorized_error)


def require(*permissions: Permissions) -> Any:
    return Security(get_current_user, scopes=[p.value.key for p in permissions])
