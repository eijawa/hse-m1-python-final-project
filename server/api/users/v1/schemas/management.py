from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, field_serializer

from server.models.users import UserModel


class UserResponseModel(BaseModel):
    username: str = Field(title="Имя пользователя в приложении")
    is_active: bool = Field(title="Активна ли учётная запись")
    roles: list[str] = Field(title="Роли пользователя")
    created_at: datetime = Field(title="Время регистрации, UTC")
    last_login_at: datetime | None = Field(title="Время последнего входа, UTC")

    @classmethod
    def from_model(cls, user: UserModel) -> Self:
        return cls(
            username=user.username,
            is_active=user.is_active,
            roles=sorted(r.name for r in user.roles),
            created_at=user.created_at,
            last_login_at=user.last_login_at,
        )


class UsersListResponseModel(BaseModel):
    items: list[UserResponseModel]
    total: int = Field(title="Всего пользователей")
    limit: int
    offset: int


class UserPermissionsResponseModel(BaseModel):
    username: str
    permissions: set[str] = Field(title="Права пользователя, собранные по его ролям")

    @field_serializer("permissions")
    def _sort(self, value: set[str]) -> list[str]:
        return sorted(value)


class SetUserRolesRequestModel(BaseModel):
    roles: set[str] = Field(title="Полный набор ролей пользователя после изменения")
