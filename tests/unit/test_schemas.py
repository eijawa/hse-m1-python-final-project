import json

import pytest
from pydantic import ValidationError

from server.api.auth.v1.schemas.authentication import SignUpRequestForm
from server.api.users.v1.schemas.self import SelfUserResponseModel
from server.core.settings import settings

_USERNAME = settings.app.auth.constraints.username
_PASSWORD = settings.app.auth.constraints.password

VALID_PASSWORD = "p" * _PASSWORD.min_length


def _sign_up_data(
    username: str = "valid_user",
    password: str = VALID_PASSWORD,
    repeated_password: str | None = None,
) -> dict[str, str]:
    return {
        "username": username,
        "password": password,
        "repeatedPassword": password if repeated_password is None else repeated_password,
    }


def test_sign_up_form_accepts_valid_data() -> None:
    form = SignUpRequestForm.model_validate(_sign_up_data())

    assert form.username == "valid_user"


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_sign_up_data(username="u" * (_USERNAME.min_length - 1)), id="username-too-short"),
        pytest.param(_sign_up_data(username="u" * (_USERNAME.max_length + 1)), id="username-too-long"),
        pytest.param(_sign_up_data(username="bad name"), id="username-with-space"),
        pytest.param(_sign_up_data(username="пользователь"), id="username-non-ascii"),
        pytest.param(_sign_up_data(password="p" * (_PASSWORD.min_length - 1)), id="password-too-short"),
        pytest.param(_sign_up_data(password="p" * (_PASSWORD.max_length + 1)), id="password-too-long"),
        pytest.param(_sign_up_data(repeated_password=VALID_PASSWORD + "x"), id="passwords-mismatch"),
    ],
)
def test_sign_up_form_rejects_invalid_data(data: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        SignUpRequestForm.model_validate(data)


def test_self_user_response_serializes_permissions_sorted() -> None:
    model = SelfUserResponseModel(username="alice", permissions={"users:me", "books:read", "users:list"})

    assert json.loads(model.model_dump_json())["permissions"] == ["books:read", "users:list", "users:me"]
