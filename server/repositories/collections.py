from collections.abc import Sequence

from sqlalchemy import Row, and_, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from server.core.lib.repository import Repository
from server.models.books import BookModel
from server.models.collections import CollectionModel
from server.models.collections_books import CollectionBookModel

# Книга в коллекции видна, только пока не скрыта из каталога
_VISIBLE_BOOK_JOIN = and_(
    BookModel.book_id == CollectionBookModel.book_id, BookModel.deleted_at.is_(None)
)


class CollectionsRepository(Repository[CollectionModel]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, model=CollectionModel)

    async def get_with_owner(self, collection_id: int) -> CollectionModel | None:
        q = (
            select(CollectionModel)
            .where(CollectionModel.collection_id == collection_id)
            .options(selectinload(CollectionModel.owner))
        )

        return await self._session.scalar(q)

    async def list_by_owner(
        self, owner_id: int, *, public_only: bool
    ) -> Sequence[Row[tuple[CollectionModel, int]]]:
        """Коллекции владельца вместе с числом видимых книг. «Избранное» идёт первым."""
        q = (
            select(CollectionModel, func.count(BookModel.book_id))
            .outerjoin(
                CollectionBookModel,
                CollectionBookModel.collection_id == CollectionModel.collection_id,
            )
            .outerjoin(BookModel, _VISIBLE_BOOK_JOIN)
            .where(CollectionModel.owner_id == owner_id)
            .group_by(CollectionModel.collection_id)
            .order_by(CollectionModel.is_default.desc(), CollectionModel.collection_id)
        )

        if public_only:
            q = q.where(CollectionModel.is_public)

        return (await self._session.execute(q)).all()

    async def name_taken(
        self, owner_id: int, name: str, *, exclude_id: int | None = None
    ) -> bool:
        q = select(CollectionModel.collection_id).where(
            CollectionModel.owner_id == owner_id,
            func.lower(CollectionModel.name) == name.lower(),
        )

        if exclude_id is not None:
            q = q.where(CollectionModel.collection_id != exclude_id)

        return await self._session.scalar(q.limit(1)) is not None

    async def delete(self, obj: CollectionModel) -> None:
        # Связи с книгами удаляет каскад в БД
        await self._session.delete(obj)

    async def list_books(
        self, collection_id: int, *, limit: int, offset: int
    ) -> Sequence[BookModel]:
        q = (
            select(BookModel)
            .join(CollectionBookModel, _VISIBLE_BOOK_JOIN)
            .where(CollectionBookModel.collection_id == collection_id)
            .order_by(CollectionBookModel.added_at, BookModel.book_id)
            .limit(limit)
            .offset(offset)
        )

        return (await self._session.scalars(q)).all()

    async def count_books(self, collection_id: int) -> int:
        q = (
            select(func.count())
            .select_from(CollectionBookModel)
            .join(BookModel, _VISIBLE_BOOK_JOIN)
            .where(CollectionBookModel.collection_id == collection_id)
        )

        return await self._session.scalar(q) or 0

    async def add_book(self, collection_id: int, book_id: int) -> None:
        # ON CONFLICT DO NOTHING: повторное и параллельное добавление не дают ошибки
        q = (
            insert(CollectionBookModel)
            .values(collection_id=collection_id, book_id=book_id)
            .on_conflict_do_nothing()
        )

        await self._session.execute(q)

    async def remove_book(self, collection_id: int, book_id: int) -> bool:
        """Удаляет книгу из коллекции. False, если книги в коллекции не было."""
        q = delete(CollectionBookModel).where(
            CollectionBookModel.collection_id == collection_id,
            CollectionBookModel.book_id == book_id,
        )

        result = await self._session.execute(q)

        return result.rowcount > 0
