from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import NotExistsError
from server.core.lib.contrib.datetime import nowutc
from server.models.books import BookModel
from server.repositories.books import BooksRepository
from server.repositories.reviews import NO_RATING, BookRating, ReviewsRepository


class BooksService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

        self._books = BooksRepository(session)
        self._reviews = ReviewsRepository(session)

    async def list_books(
        self, *, query: str | None, limit: int, offset: int
    ) -> tuple[Sequence[BookModel], int]:
        items = await self._books.list_visible(query=query, limit=limit, offset=offset)
        total = await self._books.count_visible(query=query)

        return items, total

    async def with_ratings(
        self, books: Sequence[BookModel]
    ) -> list[tuple[BookModel, BookRating]]:
        """Добавляет к книгам среднюю оценку и число оценок одним запросом на все книги."""
        ratings = await self._reviews.ratings_of([b.book_id for b in books])

        return [(b, ratings.get(b.book_id, NO_RATING)) for b in books]

    async def get_book(self, book_id: int) -> BookModel:
        obj = await self._books.get_visible(book_id)

        if obj is None:
            err = f"<Book> с {book_id=} не существует"
            raise NotExistsError(err)

        return obj

    async def create_book(
        self,
        *,
        title: str,
        author: str,
        published_year: int | None,
        description: str,
    ) -> BookModel:
        # Одно значение на обе метки: у default=nowutc они разошлись бы на микросекунды
        now = nowutc()
        obj = BookModel(
            title=title,
            author=author,
            published_year=published_year,
            description=description,
            created_at=now,
            modified_at=now,
        )
        self._books.create(obj)

        await self._session.flush()
        return obj

    async def update_book(self, book_id: int, changes: dict[str, Any]) -> BookModel:
        obj = await self.get_book(book_id)

        for field, value in changes.items():
            setattr(obj, field, value)

        obj.modified_at = nowutc()

        await self._session.flush()
        return obj

    async def delete_book(self, book_id: int) -> None:
        obj = await self.get_book(book_id)

        obj.deleted_at = obj.modified_at = nowutc()

        await self._session.flush()
