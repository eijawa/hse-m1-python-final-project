from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.repository import Repository
from server.models.permissions import PermissionModel


class PermissionsRepository(Repository[PermissionModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=PermissionModel)
