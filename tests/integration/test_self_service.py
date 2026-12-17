import httpx
import pytest

from tests.integration.helpers import (
    DEFAULT_PASSWORD,
    CreateUser,
    SignIn,
    bearer,
    issue_tokens,
    refresh,
)

NEW_PASSWORD = "brand-new-password"


def _password_form(
    current: str = DEFAULT_PASSWORD, new: str = NEW_PASSWORD, repeated: str | None = None
) -> dict[str, str]:
    return {
        "currentPassword": current,
        "newPassword": new,
        "repeatedNewPassword": new if repeated is None else repeated,
    }


async def test_change_password_switches_credentials_and_revokes_sessions(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    tokens = await issue_tokens(sign_in, "alice")

    response = await client.patch(
        "/users/v1/me/password",
        data=_password_form(),
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 204
    assert (await refresh(client, tokens["refresh_token"])).status_code == 401
    assert (await sign_in("alice", DEFAULT_PASSWORD)).status_code == 401
    assert (await sign_in("alice", NEW_PASSWORD)).status_code == 200


async def test_change_password_with_wrong_current_returns_bad_request(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    tokens = await issue_tokens(sign_in, "alice")

    response = await client.patch(
        "/users/v1/me/password",
        data=_password_form(current="not-my-password"),
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 400
    # Сессии не тронуты
    assert (await refresh(client, tokens["refresh_token"])).status_code == 200


@pytest.mark.parametrize(
    "form",
    [
        _password_form(repeated="something-else"),
        _password_form(new=DEFAULT_PASSWORD),
        _password_form(new="short"),
    ],
    ids=["mismatch", "same-as-current", "too-short"],
)
async def test_change_password_validation(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn, form: dict
) -> None:
    await create_user("alice")
    tokens = await issue_tokens(sign_in, "alice")

    response = await client.patch(
        "/users/v1/me/password", data=form, headers=bearer(tokens["access_token"])
    )

    assert response.status_code == 422


async def test_sign_out_all_revokes_every_refresh_token(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    first = await issue_tokens(sign_in, "alice")
    second = await issue_tokens(sign_in, "alice")

    response = await client.post(
        "/auth/v1/sign-out-all", headers=bearer(second["access_token"])
    )

    assert response.status_code == 204
    for tokens in (first, second):
        assert (await refresh(client, tokens["refresh_token"])).status_code == 401


async def test_sign_out_all_requires_authentication(client: httpx.AsyncClient) -> None:
    response = await client.post("/auth/v1/sign-out-all")

    assert response.status_code == 401
