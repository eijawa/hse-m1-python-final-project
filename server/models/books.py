from datetime import datetime

from sqlalchemy import TIMESTAMP, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc


class BookModel(SQLAORMBase):
    __tablename__ = "books"

    book_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    title: Mapped[str] = mapped_column(String(256))
    author: Mapped[str] = mapped_column(String(256))
    published_year: Mapped[int | None] = mapped_column(SmallInteger(), nullable=True)
    description: Mapped[str] = mapped_column(Text(), default=str)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    modified_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )

    # Книга не удаляется физически, чтобы к ней остались привязаны рецензии и оценки.
    # NULL - книга видна в каталоге
    deleted_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
