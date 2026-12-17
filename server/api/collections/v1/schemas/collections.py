from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from server.models.collections import CollectionModel

CollectionName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]


class CollectionCreateRequestModel(BaseModel):
    name: CollectionName = Field(title="Название коллекции")
    is_public: bool = Field(default=False, title="Видна ли коллекция другим")


class CollectionUpdateRequestModel(BaseModel):
    """Частичное изменение: меняются только переданные поля."""

    name: CollectionName | None = Field(default=None, title="Название коллекции")
    is_public: bool | None = Field(default=None, title="Видна ли коллекция другим")

    @model_validator(mode="after")
    def check_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Не передано ни одного поля для изменения")

        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"Поле {name} не может быть null")

        return self


class CollectionResponseModel(BaseModel):
    id: int = Field(title="Идентификатор коллекции")
    name: str = Field(title="Название")
    owner: str = Field(title="Имя владельца")
    is_public: bool = Field(title="Видна ли коллекция другим")
    is_default: bool = Field(title="Коллекция «Избранное»")
    books_count: int = Field(title="Число книг в коллекции")
    created_at: datetime = Field(title="Время создания, UTC")
    modified_at: datetime = Field(title="Время последнего изменения, UTC")

    @classmethod
    def from_model(
        cls, collection: CollectionModel, *, owner: str, books_count: int
    ) -> Self:
        return cls(
            id=collection.collection_id,
            name=collection.name,
            owner=owner,
            is_public=collection.is_public,
            is_default=collection.is_default,
            books_count=books_count,
            created_at=collection.created_at,
            modified_at=collection.modified_at,
        )
