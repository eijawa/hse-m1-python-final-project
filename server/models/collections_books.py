from datetime import datetime

from sqlalchemy import TIMESTAMP, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc


class CollectionBookModel(SQLAORMBase):
    __tablename__ = "collections_books"

    collection_id: Mapped[int] = mapped_column(
        ForeignKey("collections.collection_id", ondelete="CASCADE"), primary_key=True
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.book_id", ondelete="CASCADE"), primary_key=True
    )

    added_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
