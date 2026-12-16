"""Управление пользователями. Доступно по отдельным правам, по умолчанию у роли admin."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import (
    HTTP_204_NO_CONTENT,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
    HTTP_422_UNPROCESSABLE_CONTENT,
)

from server.api.deps import postgres, require
from server.api.users.v1.router import router
from server.api.users.v1.schemas.management import (
    SetUserRolesRequestModel,
    UserPermissionsResponseModel,
    UserResponseModel,
    UsersListResponseModel,
)
from server.core.exc import NotExistsError, SelfModificationError
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.auth import AuthService
from server.services.users import UnknownRolesError, UsersService

# Префикс @ отделяет имя пользователя от служебных путей вроде /me
USER_PATH = "/@{username}"

_NOT_FOUND = HTTPException(
    status_code=HTTP_404_NOT_FOUND, detail="Пользователь не найден"
)


def _self_modification(err: SelfModificationError) -> HTTPException:
    return HTTPException(status_code=HTTP_409_CONFLICT, detail=str(err))


@router.get("", response_model=UsersListResponseModel)
async def list_users(
    _: Annotated[UserModel, require(Permissions.users_list)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await UsersService(dbsession).list_users(limit=limit, offset=offset)

    return UsersListResponseModel(
        items=[UserResponseModel.from_model(u) for u in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(USER_PATH, response_model=UserResponseModel)
async def get_user(
    username: str,
    _: Annotated[UserModel, require(Permissions.users_read)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    try:
        user = await UsersService(dbsession).get_user(username)
    except NotExistsError:
        raise _NOT_FOUND

    return UserResponseModel.from_model(user)


@router.get(f"{USER_PATH}/permissions", response_model=UserPermissionsResponseModel)
async def get_user_permissions(
    username: str,
    _: Annotated[UserModel, require(Permissions.users_read)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    try:
        user = await UsersService(dbsession).get_user(username)
    except NotExistsError:
        raise _NOT_FOUND

    return UserPermissionsResponseModel(
        username=user.username, permissions=user.permission_codes
    )


@router.put(f"{USER_PATH}/roles", response_model=UserResponseModel)
async def set_user_roles(
    username: str,
    body: SetUserRolesRequestModel,
    actor: Annotated[UserModel, require(Permissions.users_roles)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Заменяет набор ролей пользователя целиком. Свои роли менять нельзя."""
    try:
        user = await UsersService(dbsession).set_roles(username, body.roles, actor=actor)
    except NotExistsError:
        raise _NOT_FOUND
    except SelfModificationError as err:
        raise _self_modification(err)
    except UnknownRolesError as err:
        raise HTTPException(status_code=HTTP_422_UNPROCESSABLE_CONTENT, detail=str(err))

    return UserResponseModel.from_model(user)


async def _set_active(
    username: str, *, is_active: bool, actor: UserModel, dbsession: AsyncSession
) -> None:
    try:
        await UsersService(dbsession).set_active(
            username, is_active=is_active, actor=actor
        )
    except NotExistsError:
        raise _NOT_FOUND
    except SelfModificationError as err:
        raise _self_modification(err)


@router.post(f"{USER_PATH}/deactivate", status_code=HTTP_204_NO_CONTENT)
async def deactivate_user(
    username: str,
    actor: Annotated[UserModel, require(Permissions.users_deactivate)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Деактивирует пользователя и отзывает его refresh-токены. Себя деактивировать нельзя."""
    await _set_active(username, is_active=False, actor=actor, dbsession=dbsession)


@router.post(f"{USER_PATH}/reactivate", status_code=HTTP_204_NO_CONTENT)
async def reactivate_user(
    username: str,
    actor: Annotated[UserModel, require(Permissions.users_deactivate)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    await _set_active(username, is_active=True, actor=actor, dbsession=dbsession)


@router.delete(f"{USER_PATH}/sessions", status_code=HTTP_204_NO_CONTENT)
async def drop_user_sessions(
    username: str,
    _: Annotated[UserModel, require(Permissions.users_sessions)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Отзывает все refresh-токены пользователя.

    Выданные access-токены продолжают работать до истечения срока жизни.
    """
    try:
        user = await UsersService(dbsession).get_user(username)
    except NotExistsError:
        raise _NOT_FOUND

    await AuthService(dbsession).revoke_all_refresh_tokens(user)
