from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import SQLAORMBase
from server.core.lib.contrib.datetime import nowutc

if TYPE_CHECKING:
    from server.models.users import UserModel


class RefreshTokenModel(SQLAORMBase):
    __tablename__ = "auth_refresh_tokens"

    refresh_token_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )

    token_hash: Mapped[str] = mapped_column(Text(), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), default=nowutc
    )
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )

    # Relations
    user: Mapped["UserModel"] = relationship(
        back_populates="refresh_tokens", lazy="raise"
    )
