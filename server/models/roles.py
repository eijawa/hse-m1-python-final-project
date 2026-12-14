from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc

if TYPE_CHECKING:
    from server.models.permissions import PermissionModel
    from server.models.users import UserModel


class RoleModel(SQLAORMBase):
    __tablename__ = "roles"

    role_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(32), unique=True)
    description: Mapped[str] = mapped_column(Text(), default=str)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    modified_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )

    # Relations
    users: Mapped[list["UserModel"]] = relationship(
        secondary="users_roles", back_populates="roles", lazy="raise"
    )
    permissions: Mapped[list["PermissionModel"]] = relationship(
        secondary="roles_permissions", back_populates="roles", lazy="raise"
    )
