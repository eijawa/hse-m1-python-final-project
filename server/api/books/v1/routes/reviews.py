"""Отзывы и оценки книг. Читают все, включая анонимов; пишет вошедший пользователь
по праву reviews:write, один отзыв на книгу; меняет и удаляет только reviews:moderate."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import (
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
)

from server.api.books.v1.router import router
from server.api.books.v1.schemas.reviews import (
    ReviewCreateRequestModel,
    ReviewResponseModel,
    ReviewsListResponseModel,
    ReviewUpdateRequestModel,
)
from server.api.deps import postgres, require
from server.core.exc import AlreadyExistsError, NotExistsError
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.reviews import ReviewsService

REVIEWS_PATH = "/{book_id}/reviews"
REVIEW_PATH = f"{REVIEWS_PATH}/{{review_id}}"

_BOOK_NOT_FOUND = HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Книга не найдена")
_NOT_FOUND = HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Отзыв не найден")


@router.get(REVIEWS_PATH, response_model=ReviewsListResponseModel)
async def list_reviews(
    book_id: int,
    dbsession: Annotated[AsyncSession, Depends(postgres)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Отзывы на книгу, сначала новые."""
    try:
        items, total = await ReviewsService(dbsession).list_reviews(
            book_id, limit=limit, offset=offset
        )
    except NotExistsError:
        raise _BOOK_NOT_FOUND

    return ReviewsListResponseModel(
        items=[ReviewResponseModel.from_model(r) for r in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(REVIEWS_PATH, status_code=HTTP_201_CREATED, response_model=ReviewResponseModel)
async def create_review(
    book_id: int,
    body: ReviewCreateRequestModel,
    actor: Annotated[UserModel, require(Permissions.reviews_write)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Оценка обязательна, текст - нет. Один отзыв пользователя на книгу."""
    try:
        review = await ReviewsService(dbsession).create(
            book_id, actor, rating=body.rating, text=body.text
        )
    except AlreadyExistsError as e:
        raise HTTPException(status_code=HTTP_409_CONFLICT, detail=str(e))
    except NotExistsError:
        raise _BOOK_NOT_FOUND

    return ReviewResponseModel.from_model(review)


@router.patch(REVIEW_PATH, response_model=ReviewResponseModel)
async def update_review(
    book_id: int,
    review_id: int,
    body: ReviewUpdateRequestModel,
    _: Annotated[UserModel, require(Permissions.reviews_moderate)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    """Меняет только переданные поля."""
    try:
        review = await ReviewsService(dbsession).update(
            book_id, review_id, body.model_dump(exclude_unset=True)
        )
    except NotExistsError:
        raise _NOT_FOUND

    return ReviewResponseModel.from_model(review)


@router.delete(REVIEW_PATH, status_code=HTTP_204_NO_CONTENT)
async def delete_review(
    book_id: int,
    review_id: int,
    _: Annotated[UserModel, require(Permissions.reviews_moderate)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Удаляет отзыв насовсем: после этого автор может оставить новый."""
    try:
        await ReviewsService(dbsession).delete(book_id, review_id)
    except NotExistsError:
        raise _NOT_FOUND
