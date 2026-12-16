"""Каталог книг. Просмотр открыт всем, включая анонимов; изменение - по праву books:write."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT, HTTP_404_NOT_FOUND

from server.api.books.v1.router import router
from server.api.books.v1.schemas.catalog import (
    BOOK_TEXT_MAX_LENGTH,
    BookCreateRequestModel,
    BookResponseModel,
    BooksListResponseModel,
    BookUpdateRequestModel,
)
from server.api.deps import postgres, require
from server.core.exc import NotExistsError
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.books import BooksService

BOOK_PATH = "/{book_id}"

_NOT_FOUND = HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Книга не найдена")


@router.get("", response_model=BooksListResponseModel)
async def list_books(
    dbsession: Annotated[AsyncSession, Depends(postgres)],
    q: Annotated[
        str | None,
        Query(
            max_length=BOOK_TEXT_MAX_LENGTH,
            description="Поиск по подстроке в названии и авторе, без учёта регистра",
        ),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await BooksService(dbsession).list_books(
        query=q, limit=limit, offset=offset
    )

    return BooksListResponseModel(
        items=[BookResponseModel.from_model(b) for b in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(BOOK_PATH, response_model=BookResponseModel)
async def get_book(
    book_id: int,
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    try:
        book = await BooksService(dbsession).get_book(book_id)
    except NotExistsError:
        raise _NOT_FOUND

    return BookResponseModel.from_model(book)


@router.post("", status_code=HTTP_201_CREATED, response_model=BookResponseModel)
async def create_book(
    body: BookCreateRequestModel,
    _: Annotated[UserModel, require(Permissions.books_write)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    book = await BooksService(dbsession).create_book(**body.model_dump())

    return BookResponseModel.from_model(book)


@router.patch(BOOK_PATH, response_model=BookResponseModel)
async def update_book(
    book_id: int,
    body: BookUpdateRequestModel,
    _: Annotated[UserModel, require(Permissions.books_write)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Меняет только переданные поля."""
    try:
        book = await BooksService(dbsession).update_book(
            book_id, body.model_dump(exclude_unset=True)
        )
    except NotExistsError:
        raise _NOT_FOUND

    return BookResponseModel.from_model(book)


@router.delete(BOOK_PATH, status_code=HTTP_204_NO_CONTENT)
async def delete_book(
    book_id: int,
    _: Annotated[UserModel, require(Permissions.books_write)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Скрывает книгу из каталога. Запись остаётся в БД."""
    try:
        await BooksService(dbsession).delete_book(book_id)
    except NotExistsError:
        raise _NOT_FOUND
