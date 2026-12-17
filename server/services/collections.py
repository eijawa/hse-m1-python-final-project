from collections.abc import Sequence
from typing import Any

from sqlalchemy import Row
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError, NotExistsError
from server.core.lib.contrib.datetime import nowutc
from server.models.books import BookModel
from server.models.collections import CollectionModel
from server.models.users import UserModel
from server.repositories.collections import CollectionsRepository
from server.repositories.reviews import BookRating
from server.repositories.users import UsersRepository
from server.services.books import BooksService

DEFAULT_COLLECTION_NAME = "Избранное"


def default_collection() -> CollectionModel:
    """Коллекция «Избранное», которая создаётся вместе с пользователем."""
    return CollectionModel(
        name=DEFAULT_COLLECTION_NAME, is_public=False, is_default=True
    )


class DefaultCollectionError(ValueError):
    """Попытка изменить или удалить «Избранное»."""


class BookNotFoundError(NotExistsError):
    """Книги нет в каталоге или в коллекции. Текст ошибки показывается клиенту."""


class CollectionsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

        self._collections = CollectionsRepository(session)
        self._users = UsersRepository(session)
        self._books = BooksService(session)

    async def get_visible(
        self, collection_id: int, viewer: UserModel | None
    ) -> CollectionModel:
        """Своя коллекция или чужая открытая.

        Чужая закрытая неотличима от несуществующей, чтобы не раскрывать её наличие.
        """
        obj = await self._collections.get_with_owner(collection_id)

        is_owner = viewer is not None and obj is not None and obj.owner_id == viewer.user_id
        if obj is None or not (obj.is_public or is_owner):
            err = f"<Collection> с {collection_id=} не существует"
            raise NotExistsError(err)

        return obj

    async def get_owned(self, collection_id: int, actor: UserModel) -> CollectionModel:
        """Только своя коллекция: все изменения идут через неё."""
        obj = await self._collections.get_with_owner(collection_id)

        if obj is None or obj.owner_id != actor.user_id:
            err = f"<Collection> с {collection_id=} не существует"
            raise NotExistsError(err)

        return obj

    async def count_books(self, collection_id: int) -> int:
        return await self._collections.count_books(collection_id)

    async def list_own(
        self, actor: UserModel
    ) -> Sequence[Row[tuple[CollectionModel, int]]]:
        return await self._collections.list_by_owner(actor.user_id, public_only=False)

    async def list_public_of(
        self, username: str
    ) -> Sequence[Row[tuple[CollectionModel, int]]]:
        owner = await self._users.get(username=username)

        if owner is None:
            err = f"<User> с {username=} не существует"
            raise NotExistsError(err)

        return await self._collections.list_by_owner(owner.user_id, public_only=True)

    async def create(
        self, actor: UserModel, *, name: str, is_public: bool
    ) -> CollectionModel:
        if await self._collections.name_taken(actor.user_id, name):
            err = f"<Collection> с {name=} уже есть у пользователя"
            raise AlreadyExistsError(err)

        now = nowutc()
        obj = CollectionModel(
            owner_id=actor.user_id,
            name=name,
            is_public=is_public,
            created_at=now,
            modified_at=now,
        )
        self._collections.create(obj)

        await self._session.flush()
        return obj

    async def update(
        self, collection_id: int, actor: UserModel, changes: dict[str, Any]
    ) -> CollectionModel:
        obj = await self.get_owned(collection_id, actor)

        if obj.is_default:
            raise DefaultCollectionError("Коллекцию «Избранное» нельзя изменить")

        name = changes.get("name")
        if name is not None and await self._collections.name_taken(
            actor.user_id, name, exclude_id=collection_id
        ):
            err = f"<Collection> с {name=} уже есть у пользователя"
            raise AlreadyExistsError(err)

        for field, value in changes.items():
            setattr(obj, field, value)

        obj.modified_at = nowutc()

        await self._session.flush()
        return obj

    async def delete(self, collection_id: int, actor: UserModel) -> None:
        obj = await self.get_owned(collection_id, actor)

        if obj.is_default:
            raise DefaultCollectionError("Коллекцию «Избранное» нельзя удалить")

        await self._collections.delete(obj)
        await self._session.flush()

    async def list_books(
        self, collection_id: int, viewer: UserModel | None, *, limit: int, offset: int
    ) -> tuple[list[tuple[BookModel, BookRating]], int]:
        await self.get_visible(collection_id, viewer)

        items = await self._collections.list_books(
            collection_id, limit=limit, offset=offset
        )
        total = await self._collections.count_books(collection_id)

        return await self._books.with_ratings(items), total

    async def add_book(
        self, collection_id: int, book_id: int, actor: UserModel
    ) -> None:
        await self.get_owned(collection_id, actor)

        try:
            await self._books.get_book(book_id)
        except NotExistsError:
            raise BookNotFoundError("Книга не найдена") from None

        await self._collections.add_book(collection_id, book_id)

    async def remove_book(
        self, collection_id: int, book_id: int, actor: UserModel
    ) -> None:
        await self.get_owned(collection_id, actor)

        if not await self._collections.remove_book(collection_id, book_id):
            raise BookNotFoundError("Книги нет в коллекции")
