from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from server.core.lib.repository import Repository
from server.models.roles import RoleModel


class RolesRepository(Repository[RoleModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=RoleModel)

    async def get_with_permissions(self, **kwargs) -> RoleModel | None:
        q = self._build_search_q(**kwargs)

        q = q.options(selectinload(RoleModel.permissions))

        return await self._session.scalar(q)

    # = Этот блок должен использоваться только для больших коллекций,
    # когда кол-во прав перерастет за N
    async def append_permission(
        self, name: str, permissions_codes: list[str]
    ) -> None: ...

    async def remove_permission(self) -> None: ...

    async def replace_permissions(self) -> None: ...

    # =
