from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from server.core.db import SQLAORMBase


class RolePermissionModel(SQLAORMBase):
    __tablename__ = "roles_permissions"

    role_id: Mapped[int] = mapped_column(ForeignKey("roles.role_id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.permission_id"), primary_key=True)
