from collections.abc import Sequence

from sqlalchemy import func, select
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

    async def list_with_roles(self, *, limit: int, offset: int) -> Sequence[UserModel]:
        q = (
            select(UserModel)
            .options(selectinload(UserModel.roles))
            .order_by(UserModel.user_id)
            .limit(limit)
            .offset(offset)
        )

        return (await self._session.scalars(q)).all()

    async def count(self) -> int:
        q = select(func.count()).select_from(UserModel)

        return await self._session.scalar(q) or 0
