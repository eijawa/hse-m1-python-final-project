from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from server.core.lib.contrib.datetime import nowutc
from server.models.books import BookModel
from server.repositories.reviews import BookRating

BOOK_TEXT_MAX_LENGTH = 256

BookText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=BOOK_TEXT_MAX_LENGTH),
]


def _check_year(value: int) -> int:
    # Верхняя граница зависит от текущей даты, поэтому не задаётся через Field(le=...)
    if not 1 <= value <= nowutc().year:
        raise ValueError("Год издания должен быть от 1 до текущего года")

    return value


PublishedYear = Annotated[int, AfterValidator(_check_year)]


class BookCreateRequestModel(BaseModel):
    title: BookText = Field(title="Название")
    author: BookText = Field(title="Автор")
    published_year: PublishedYear | None = Field(default=None, title="Год издания")
    description: str = Field(default="", title="Описание")


class BookUpdateRequestModel(BaseModel):
    """Частичное изменение: меняются только переданные поля."""

    title: BookText | None = Field(default=None, title="Название")
    author: BookText | None = Field(default=None, title="Автор")
    published_year: PublishedYear | None = Field(
        default=None, title="Год издания, null стирает год"
    )
    description: str | None = Field(default=None, title="Описание")

    @model_validator(mode="after")
    def check_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Не передано ни одного поля для изменения")

        for name in ("title", "author", "description"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"Поле {name} не может быть null")

        return self


class BookResponseModel(BaseModel):
    id: int = Field(title="Идентификатор книги")
    title: str = Field(title="Название")
    author: str = Field(title="Автор")
    published_year: int | None = Field(title="Год издания")
    description: str = Field(title="Описание")
    created_at: datetime = Field(title="Время добавления, UTC")
    modified_at: datetime = Field(title="Время последнего изменения, UTC")
    rating_avg: float | None = Field(
        title="Средняя оценка, округлённая до 2 знаков; null, если оценок нет"
    )
    ratings_count: int = Field(title="Число оценок")

    @classmethod
    def from_model(cls, book: BookModel, rating: BookRating) -> Self:
        return cls(
            id=book.book_id,
            title=book.title,
            author=book.author,
            published_year=book.published_year,
            description=book.description,
            created_at=book.created_at,
            modified_at=book.modified_at,
            rating_avg=rating.avg,
            ratings_count=rating.count,
        )


class BooksListResponseModel(BaseModel):
    items: list[BookResponseModel]
    total: int = Field(title="Всего книг, подходящих под запрос")
    limit: int
    offset: int
