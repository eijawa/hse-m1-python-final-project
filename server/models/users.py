from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc

if TYPE_CHECKING:
    from server.models.collections import CollectionModel
    from server.models.roles import RoleModel
    from server.models.tokens import RefreshTokenModel


class UserModel(SQLAORMBase):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    username: Mapped[str] = mapped_column(String(32), unique=True)

    password_hash: Mapped[str] = mapped_column()

    is_active: Mapped[bool] = mapped_column(Boolean(), default=True)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    modified_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )

    # Relations
    roles: Mapped[list["RoleModel"]] = relationship(
        secondary="users_roles", back_populates="users", lazy="raise"
    )
    refresh_tokens: Mapped[list["RefreshTokenModel"]] = relationship(
        back_populates="user", lazy="raise", passive_deletes=True
    )
    collections: Mapped[list["CollectionModel"]] = relationship(
        back_populates="owner", lazy="raise", passive_deletes=True
    )

    @property
    def permission_codes(self) -> set[str]:
        return {p.code for role in self.roles for p in role.permissions}
