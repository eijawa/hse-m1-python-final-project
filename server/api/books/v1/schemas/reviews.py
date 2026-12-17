from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from server.models.reviews import ReviewModel

REVIEW_TEXT_MAX_LENGTH = 2000

Rating = Annotated[int, Field(ge=1, le=5)]


def _empty_to_none(value: str) -> str | None:
    # «Без текста» хранится одним способом: NULL, а не пустой строкой
    return value or None


ReviewText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=REVIEW_TEXT_MAX_LENGTH),
    AfterValidator(_empty_to_none),
]


class ReviewCreateRequestModel(BaseModel):
    rating: Rating = Field(title="Оценка от 1 до 5")
    text: ReviewText | None = Field(default=None, title="Текст отзыва")


class ReviewUpdateRequestModel(BaseModel):
    """Частичное изменение: меняются только переданные поля."""

    rating: Rating | None = Field(default=None, title="Оценка от 1 до 5")
    text: ReviewText | None = Field(default=None, title="Текст отзыва, null стирает текст")

    @model_validator(mode="after")
    def check_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Не передано ни одного поля для изменения")

        if "rating" in self.model_fields_set and self.rating is None:
            raise ValueError("Поле rating не может быть null")

        return self


class ReviewResponseModel(BaseModel):
    id: int = Field(title="Идентификатор отзыва")
    book_id: int = Field(title="Идентификатор книги")
    author: str = Field(title="Имя пользователя автора")
    rating: int = Field(title="Оценка от 1 до 5")
    text: str | None = Field(title="Текст отзыва; null, если отзыв только с оценкой")
    created_at: datetime = Field(title="Время создания, UTC")
    modified_at: datetime = Field(title="Время последнего изменения, UTC")

    @classmethod
    def from_model(cls, review: ReviewModel) -> Self:
        return cls(
            id=review.review_id,
            book_id=review.book_id,
            author=review.author.username,
            rating=review.rating,
            text=review.text,
            created_at=review.created_at,
            modified_at=review.modified_at,
        )


class ReviewsListResponseModel(BaseModel):
    items: list[ReviewResponseModel]
    total: int = Field(title="Всего отзывов на книгу")
    limit: int
    offset: int
