"""Коллекции книг пользователя.

Свои коллекции меняет только владелец. Открытые коллекции видны всем, включая анонимов.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import (
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
)

from server.api.books.v1.schemas.catalog import BookResponseModel, BooksListResponseModel
from server.api.collections.v1.router import router
from server.api.collections.v1.schemas.collections import (
    CollectionCreateRequestModel,
    CollectionResponseModel,
    CollectionUpdateRequestModel,
)
from server.api.deps import get_optional_user, postgres, require
from server.core.exc import AlreadyExistsError, NotExistsError
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.collections import (
    BookNotFoundError,
    CollectionsService,
    DefaultCollectionError,
)

# :int не даёт пути /@{username} попасть сюда и получить 422 вместо своего маршрута
COLLECTION_PATH = "/{collection_id:int}"
COLLECTION_BOOK_PATH = f"{COLLECTION_PATH}/books/{{book_id:int}}"

_NOT_FOUND = HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Коллекция не найдена")
_NAME_TAKEN = HTTPException(
    status_code=HTTP_409_CONFLICT, detail="Коллекция с таким названием уже есть"
)


def _conflict(err: Exception) -> HTTPException:
    return HTTPException(status_code=HTTP_409_CONFLICT, detail=str(err))


@router.post("", status_code=HTTP_201_CREATED, response_model=CollectionResponseModel)
async def create_collection(
    body: CollectionCreateRequestModel,
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    try:
        collection = await CollectionsService(dbsession).create(
            actor, name=body.name, is_public=body.is_public
        )
    except AlreadyExistsError:
        raise _NAME_TAKEN

    return CollectionResponseModel.from_model(
        collection, owner=actor.username, books_count=0
    )


@router.get("", response_model=list[CollectionResponseModel])
async def list_own_collections(
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Все свои коллекции, «Избранное» первым."""
    rows = await CollectionsService(dbsession).list_own(actor)

    return [
        CollectionResponseModel.from_model(c, owner=actor.username, books_count=n)
        for c, n in rows
    ]


@router.get("/@{username}", response_model=list[CollectionResponseModel])
async def list_public_collections(
    username: str,
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Открытые коллекции пользователя."""
    try:
        rows = await CollectionsService(dbsession).list_public_of(username)
    except NotExistsError:
        raise HTTPException(
            status_code=HTTP_404_NOT_FOUND, detail="Пользователь не найден"
        )

    return [
        CollectionResponseModel.from_model(c, owner=username, books_count=n)
        for c, n in rows
    ]


@router.get(COLLECTION_PATH, response_model=CollectionResponseModel)
async def get_collection(
    collection_id: int,
    viewer: Annotated[UserModel | None, Depends(get_optional_user)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    service = CollectionsService(dbsession)

    try:
        collection = await service.get_visible(collection_id, viewer)
    except NotExistsError:
        raise _NOT_FOUND

    return CollectionResponseModel.from_model(
        collection,
        owner=collection.owner.username,
        books_count=await service.count_books(collection_id),
    )


@router.get(f"{COLLECTION_PATH}/books", response_model=BooksListResponseModel)
async def list_collection_books(
    collection_id: int,
    viewer: Annotated[UserModel | None, Depends(get_optional_user)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Книги коллекции в порядке добавления. Скрытые из каталога книги не показываются."""
    try:
        items, total = await CollectionsService(dbsession).list_books(
            collection_id, viewer, limit=limit, offset=offset
        )
    except NotExistsError:
        raise _NOT_FOUND

    return BooksListResponseModel(
        items=[BookResponseModel.from_model(b, rating) for b, rating in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(COLLECTION_PATH, response_model=CollectionResponseModel)
async def update_collection(
    collection_id: int,
    body: CollectionUpdateRequestModel,
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Меняет название или видимость. «Избранное» не меняется."""
    service = CollectionsService(dbsession)

    try:
        collection = await service.update(
            collection_id, actor, body.model_dump(exclude_unset=True)
        )
    except NotExistsError:
        raise _NOT_FOUND
    except DefaultCollectionError as err:
        raise _conflict(err)
    except AlreadyExistsError:
        raise _NAME_TAKEN

    return CollectionResponseModel.from_model(
        collection,
        owner=actor.username,
        books_count=await service.count_books(collection_id),
    )


@router.delete(COLLECTION_PATH, status_code=HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: int,
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Удаляет коллекцию. Книги остаются в каталоге. «Избранное» удалить нельзя."""
    try:
        await CollectionsService(dbsession).delete(collection_id, actor)
    except NotExistsError:
        raise _NOT_FOUND
    except DefaultCollectionError as err:
        raise _conflict(err)


@router.put(COLLECTION_BOOK_PATH, status_code=HTTP_204_NO_CONTENT)
async def add_book_to_collection(
    collection_id: int,
    book_id: int,
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Добавляет книгу в коллекцию. Повторное добавление ничего не меняет."""
    try:
        await CollectionsService(dbsession).add_book(collection_id, book_id, actor)
    except BookNotFoundError as err:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail=str(err))
    except NotExistsError:
        raise _NOT_FOUND


@router.delete(COLLECTION_BOOK_PATH, status_code=HTTP_204_NO_CONTENT)
async def remove_book_from_collection(
    collection_id: int,
    book_id: int,
    actor: Annotated[UserModel, require(Permissions.collections_manage)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    try:
        await CollectionsService(dbsession).remove_book(collection_id, book_id, actor)
    except BookNotFoundError as err:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail=str(err))
    except NotExistsError:
        raise _NOT_FOUND
