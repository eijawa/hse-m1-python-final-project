from collections.abc import Awaitable, Callable

import httpx

from server.models.users import UserModel

DEFAULT_PASSWORD = "integration-password"

type CreateUser = Callable[..., Awaitable[UserModel]]
type SignIn = Callable[..., Awaitable[httpx.Response]]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def issue_tokens(
    sign_in: SignIn, username: str, password: str = DEFAULT_PASSWORD
) -> dict[str, str]:
    """Входит под пользователем и возвращает тело ответа sign-in с парой токенов."""
    response = await sign_in(username, password)
    assert response.status_code == 200, response.text
    return response.json()


async def refresh(client: httpx.AsyncClient, refresh_token: str) -> httpx.Response:
    return await client.post(
        "/auth/v1/token/refresh", data={"refresh_token": refresh_token}
    )
