from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError, NotExistsError
from server.core.lib.contrib.datetime import nowutc
from server.models.reviews import ReviewModel
from server.models.users import UserModel
from server.repositories.reviews import ReviewsRepository
from server.services.books import BooksService


class ReviewsService:
    """Отзывы на книги из каталога. На скрытую книгу отзывы не пишутся и не отдаются."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

        self._reviews = ReviewsRepository(session)
        self._books = BooksService(session)

    async def _get(self, book_id: int, review_id: int) -> ReviewModel:
        await self._books.get_book(book_id)

        obj = await self._reviews.get_for_book(book_id, review_id)
        if obj is None:
            err = f"<Review> с {review_id=} у книги {book_id=} не существует"
            raise NotExistsError(err)

        return obj

    async def list_reviews(
        self, book_id: int, *, limit: int, offset: int
    ) -> tuple[Sequence[ReviewModel], int]:
        await self._books.get_book(book_id)

        items = await self._reviews.list_for_book(book_id, limit=limit, offset=offset)
        total = await self._reviews.count_for_book(book_id)

        return items, total

    async def create(
        self, book_id: int, actor: UserModel, *, rating: int, text: str | None
    ) -> ReviewModel:
        await self._books.get_book(book_id)

        if await self._reviews.exists(book_id=book_id, user_id=actor.user_id):
            raise AlreadyExistsError("Вы уже оставили отзыв на эту книгу")

        # Одно значение на обе метки: у default=nowutc они разошлись бы на микросекунды
        now = nowutc()
        obj = ReviewModel(
            book_id=book_id,
            author=actor,
            rating=rating,
            text=text,
            created_at=now,
            modified_at=now,
        )
        self._reviews.create(obj)

        await self._session.flush()
        return obj

    async def update(
        self, book_id: int, review_id: int, changes: dict[str, Any]
    ) -> ReviewModel:
        obj = await self._get(book_id, review_id)

        for field, value in changes.items():
            setattr(obj, field, value)

        obj.modified_at = nowutc()

        await self._session.flush()
        return obj

    async def delete(self, book_id: int, review_id: int) -> None:
        obj = await self._get(book_id, review_id)

        await self._reviews.delete(obj)
        await self._session.flush()
