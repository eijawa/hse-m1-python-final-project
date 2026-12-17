import httpx

from tests.integration.helpers import CreateUser, SignIn


async def test_sign_out_revokes_refresh_token(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    tokens = (await sign_in("alice")).json()

    response = await client.post(
        "/auth/v1/sign-out", data={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 204
    refresh = await client.post(
        "/auth/v1/token/refresh", data={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401


async def test_sign_out_with_unknown_token_returns_no_content(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/auth/v1/sign-out", data={"refresh_token": "not-a-real-token"}
    )

    # Ответ не раскрывает, существовал ли токен
    assert response.status_code == 204
