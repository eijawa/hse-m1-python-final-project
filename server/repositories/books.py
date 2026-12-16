from collections.abc import Sequence

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.repository import Repository
from server.models.books import BookModel


class BooksRepository(Repository[BookModel]):
    """Работает только с видимыми книгами: скрытые (deleted_at не NULL) не возвращаются."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=BookModel)

    @staticmethod
    def _visible(query: str | None = None) -> ColumnElement[bool]:
        condition = BookModel.deleted_at.is_(None)

        if query:
            # autoescape: символы % и _ из запроса ищутся как обычные символы
            condition = and_(
                condition,
                or_(
                    BookModel.title.icontains(query, autoescape=True),
                    BookModel.author.icontains(query, autoescape=True),
                ),
            )

        return condition

    async def get_visible(self, book_id: int) -> BookModel | None:
        q = select(BookModel).where(BookModel.book_id == book_id, self._visible())

        return await self._session.scalar(q)

    async def list_visible(
        self, *, query: str | None, limit: int, offset: int
    ) -> Sequence[BookModel]:
        q = (
            select(BookModel)
            .where(self._visible(query))
            .order_by(BookModel.book_id)
            .limit(limit)
            .offset(offset)
        )

        return (await self._session.scalars(q)).all()

    async def count_visible(self, *, query: str | None) -> int:
        q = select(func.count()).select_from(BookModel).where(self._visible(query))

        return await self._session.scalar(q) or 0
