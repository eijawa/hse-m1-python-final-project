from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError
from server.models.permissions import PermissionModel
from server.repositories.permissions import PermissionsRepository


class PermissionsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._permissions = PermissionsRepository(session)

    async def create_permission(
        self, code: str, description: str | None = None
    ) -> PermissionModel:
        _exists = await self._permissions.exists(code=code)

        if _exists:
            err = f"<Permission> с {code=} уже существует"
            raise AlreadyExistsError(err)

        obj = PermissionModel(code=code, description=description or "")
        self._permissions.create(obj)

        await self._session.flush()
        return obj

    async def list_permissions(self) -> Sequence[PermissionModel]:
        return await self._permissions.list_all()
