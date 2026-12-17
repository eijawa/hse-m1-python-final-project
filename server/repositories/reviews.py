from collections.abc import Collection, Sequence
from typing import NamedTuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from server.core.lib.repository import Repository
from server.models.reviews import ReviewModel


class BookRating(NamedTuple):
    avg: float | None
    count: int


NO_RATING = BookRating(avg=None, count=0)


class ReviewsRepository(Repository[ReviewModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=ReviewModel)

    async def get_for_book(self, book_id: int, review_id: int) -> ReviewModel | None:
        q = (
            select(ReviewModel)
            .where(ReviewModel.review_id == review_id, ReviewModel.book_id == book_id)
            .options(selectinload(ReviewModel.author))
        )

        return await self._session.scalar(q)

    async def list_for_book(
        self, book_id: int, *, limit: int, offset: int
    ) -> Sequence[ReviewModel]:
        q = (
            select(ReviewModel)
            .where(ReviewModel.book_id == book_id)
            .options(selectinload(ReviewModel.author))
            .order_by(ReviewModel.created_at.desc(), ReviewModel.review_id.desc())
            .limit(limit)
            .offset(offset)
        )

        return (await self._session.scalars(q)).all()

    async def count_for_book(self, book_id: int) -> int:
        q = (
            select(func.count())
            .select_from(ReviewModel)
            .where(ReviewModel.book_id == book_id)
        )

        return await self._session.scalar(q) or 0

    async def ratings_of(self, book_ids: Collection[int]) -> dict[int, BookRating]:
        """Средняя оценка и число оценок по книгам. Книг без оценок в ответе нет."""
        if not book_ids:
            return {}

        q = (
            select(
                ReviewModel.book_id,
                func.round(func.avg(ReviewModel.rating), 2),
                func.count(),
            )
            .where(ReviewModel.book_id.in_(book_ids))
            .group_by(ReviewModel.book_id)
        )

        return {
            book_id: BookRating(avg=float(avg), count=count)
            for book_id, avg, count in await self._session.execute(q)
        }

    async def delete(self, obj: ReviewModel) -> None:
        await self._session.delete(obj)
