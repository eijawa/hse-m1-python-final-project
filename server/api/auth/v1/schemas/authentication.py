from typing import Self

from pydantic import BaseModel, Field, model_validator

from server.core.settings import settings

_AUTH_CONSTRAINTS_SETTINGS = settings.app.auth.constraints


class AuthenticationTokenResponseModel(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"


class SignUpRequestForm(BaseModel):
    username: str = Field(
        min_length=_AUTH_CONSTRAINTS_SETTINGS.username.min_length,
        max_length=_AUTH_CONSTRAINTS_SETTINGS.username.max_length,
        pattern=_AUTH_CONSTRAINTS_SETTINGS.username.pattern,
    )
    password: str = Field(
        min_length=_AUTH_CONSTRAINTS_SETTINGS.password.min_length,
        max_length=_AUTH_CONSTRAINTS_SETTINGS.password.max_length,
    )
    repeated_password: str = Field(alias="repeatedPassword")

    @model_validator(mode="after")
    def check_passwords_match(self) -> Self:
        if self.password != self.repeated_password:
            raise ValueError("Пароли не совпадают")

        return self


class RefreshTokenRequestForm(BaseModel):
    refresh_token: str


class SignOutRequestForm(RefreshTokenRequestForm):
    pass
