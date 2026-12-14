from collections.abc import Awaitable, Callable

import httpx

from server.models.users import UserModel

DEFAULT_PASSWORD = "integration-password"

type CreateUser = Callable[..., Awaitable[UserModel]]
type SignIn = Callable[..., Awaitable[httpx.Response]]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
