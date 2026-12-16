from typing import Self

from pydantic import BaseModel, Field, field_serializer, model_validator

from server.core.settings import settings

_PASSWORD_CONSTRAINTS = settings.app.auth.constraints.password


class SelfUserResponseModel(BaseModel):
    username: str = Field(title="Имя пользователя в приложении")
    permissions: set[str] = Field(
        default_factory=set, title="Права пользователя в приложении"
    )

    @field_serializer("permissions")
    def _sort(self, value: set[str]) -> list[str]:
        return sorted(value)


class ChangePasswordRequestForm(BaseModel):
    current_password: str = Field(alias="currentPassword")
    new_password: str = Field(
        alias="newPassword",
        min_length=_PASSWORD_CONSTRAINTS.min_length,
        max_length=_PASSWORD_CONSTRAINTS.max_length,
    )
    repeated_new_password: str = Field(alias="repeatedNewPassword")

    @model_validator(mode="after")
    def check_new_password(self) -> Self:
        if self.new_password != self.repeated_new_password:
            raise ValueError("Пароли не совпадают")

        if self.new_password == self.current_password:
            raise ValueError("Новый пароль совпадает с текущим")

        return self
