from collections.abc import Sequence

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError, NotExistsError
from server.models.roles import RoleModel
from server.repositories.permissions import PermissionsRepository
from server.repositories.roles import RolesRepository

logger = structlog.get_logger(__name__)


class RolesService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._roles = RolesRepository(session)
        self._permissions = PermissionsRepository(session)

    async def create_role(
        self, name: str, permissions_codes: list[str], description: str | None = None
    ) -> RoleModel:
        _exists = await self._roles.exists(name=name)

        if _exists:
            err = f"<Role> с {name=} уже существует"
            raise AlreadyExistsError(err)

        permissions = await self._permissions.stream(code=permissions_codes)
        permissions = await permissions.all()

        not_retrieved = set(permissions_codes) - {p.code for p in permissions}
        if not_retrieved:
            logger.warning(
                "Найдены устаревшие <Permission> в <Role>",
                outdated_permissions_codes=not_retrieved,
            )

        obj = RoleModel(
            name=name, description=description or "", permissions=permissions
        )
        self._roles.create(obj)

        await self._session.flush()
        return obj

    async def grant(self, name: str, permissions_codes: list[str]) -> RoleModel:
        obj = await self._roles.get_with_permissions(name=name)

        if obj is None:
            err = f"<Role> с {name=} не существует"
            raise NotExistsError(err)

        _current_permissions = {p.code for p in obj.permissions}

        permissions = await self._permissions.stream(code=permissions_codes)
        permissions = await permissions.all()

        obj.permissions.extend(
            [p for p in permissions if p.code not in _current_permissions]
        )

        await self._session.flush()
        return obj

    async def revoke(self, name: str, permissions_codes: list[str]) -> RoleModel:
        obj = await self._roles.get_with_permissions(name=name)

        if obj is None:
            err = f"<Role> с {name=} не существует"
            raise NotExistsError(err)

        permissions_codes = set(permissions_codes)

        obj.permissions = [
            p for p in obj.permissions if p.code not in permissions_codes
        ]

        await self._session.flush()
        return obj

    async def list_roles(self) -> Sequence[RoleModel]:
        return await self._roles.list_all_with_permissions()
