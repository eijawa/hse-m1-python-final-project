from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase

if TYPE_CHECKING:
    from server.models.roles import RoleModel


class PermissionModel(SQLAORMBase):
    __tablename__ = "permissions"

    permission_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    code: Mapped[str] = mapped_column(String(64), unique=True)

    description: Mapped[str] = mapped_column(Text())

    # Relations
    roles: Mapped[list["RoleModel"]] = relationship(
        secondary="roles_permissions", back_populates="permissions", lazy="raise"
    )
