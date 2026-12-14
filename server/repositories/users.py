from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from server.core.lib.repository import Repository
from server.models.roles import RoleModel
from server.models.users import UserModel


class UsersRepository(Repository[UserModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=UserModel)

    async def get_with_roles(self, **kwargs) -> UserModel | None:
        q = self._build_search_q(**kwargs)

        q = q.options(selectinload(UserModel.roles).joinedload(RoleModel.permissions))

        return await self._session.scalar(q)
