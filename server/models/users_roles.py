from datetime import datetime

from sqlalchemy import TIMESTAMP, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc


class UserRoleModel(SQLAORMBase):
    __tablename__ = "users_roles"

    role_id: Mapped[int] = mapped_column(ForeignKey("roles.role_id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)

    granted_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
