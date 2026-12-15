from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from server.core.lib.contrib.datetime import nowutc
from server.core.lib.repository import Repository
from server.models.tokens import RefreshTokenModel


class TokensRepository(Repository[RefreshTokenModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=RefreshTokenModel)

    async def get_with_user_for_update(self, **kwargs) -> RefreshTokenModel | None:
        q = (
            self._build_search_q(**kwargs)
            .options(selectinload(RefreshTokenModel.user))
            .with_for_update(of=RefreshTokenModel)
        )

        return await self._session.scalar(q)

    async def revoke_all(self, *, user_id: int) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=nowutc())
        )
