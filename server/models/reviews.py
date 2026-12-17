from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    TIMESTAMP,
    CheckConstraint,
    ForeignKey,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc

if TYPE_CHECKING:
    from server.models.users import UserModel


class ReviewModel(SQLAORMBase):
    __tablename__ = "reviews"
    __table_args__ = (
        # Один отзыв пользователя на книгу. Индекс начинается с book_id
        # и заодно обслуживает выборку отзывов книги
        UniqueConstraint("book_id", "user_id", name="uq_reviews_book_id_user_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
    )

    review_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.book_id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE")
    )

    rating: Mapped[int] = mapped_column(SmallInteger())
    # NULL - отзыв только с оценкой
    text: Mapped[str | None] = mapped_column(Text(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    modified_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )

    # Relations
    author: Mapped["UserModel"] = relationship(lazy="raise")
