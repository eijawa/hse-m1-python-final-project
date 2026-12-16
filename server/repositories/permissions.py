from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.repository import Repository
from server.models.permissions import PermissionModel


class PermissionsRepository(Repository[PermissionModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=PermissionModel)

    async def list_all(self) -> Sequence[PermissionModel]:
        q = select(PermissionModel).order_by(PermissionModel.code)

        return (await self._session.scalars(q)).all()
