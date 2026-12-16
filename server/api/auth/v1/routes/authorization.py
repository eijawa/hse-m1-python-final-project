"""Справочники ролей и прав.

Права задаются в коде (`Permissions`) и синхронизируются с БД при старте,
поэтому через API они только читаются.
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from server.api.auth.v1.router import router
from server.api.auth.v1.schemas.authorization import (
    PermissionResponseModel,
    RoleResponseModel,
)
from server.api.deps import postgres, require
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.permissions import PermissionsService
from server.services.roles import RolesService


@router.get("/roles", response_model=list[RoleResponseModel])
async def list_roles(
    _: Annotated[UserModel, require(Permissions.roles_list)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    roles = await RolesService(dbsession).list_roles()

    return [RoleResponseModel.from_model(r) for r in roles]


@router.get("/permissions", response_model=list[PermissionResponseModel])
async def list_permissions(
    _: Annotated[UserModel, require(Permissions.permissions_list)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    permissions = await PermissionsService(dbsession).list_permissions()

    return [PermissionResponseModel.from_model(p) for p in permissions]
