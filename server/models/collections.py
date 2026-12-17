from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, Boolean, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc

if TYPE_CHECKING:
    from server.models.users import UserModel


class CollectionModel(SQLAORMBase):
    __tablename__ = "collections"

    collection_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE")
    )

    name: Mapped[str] = mapped_column(String(64))

    is_public: Mapped[bool] = mapped_column(Boolean(), default=False)
    # Коллекция по умолчанию («Избранное»): есть у каждого пользователя, не меняется и не удаляется
    is_default: Mapped[bool] = mapped_column(Boolean(), default=False)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    modified_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )

    # Relations
    owner: Mapped["UserModel"] = relationship(
        back_populates="collections", lazy="raise"
    )


# Индексы с выражениями объявлены после класса: внутри него колонки ещё не готовы
# Название уникально у владельца без учёта регистра
Index(
    "uq_collections_owner_id_name",
    CollectionModel.owner_id,
    func.lower(CollectionModel.name),
    unique=True,
)
# Не больше одной коллекции по умолчанию у пользователя
Index(
    "uq_collections_owner_id_default",
    CollectionModel.owner_id,
    unique=True,
    postgresql_where=text("is_default"),
)
