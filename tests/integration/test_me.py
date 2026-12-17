import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.security.tokens import create_access_token
from server.core.settings import settings
from tests.integration.helpers import CreateUser, SignIn, bearer

ME_URL = "/users/v1/me"

_JWT = settings.app.auth.jwt


async def _token(sign_in: SignIn, username: str) -> str:
    response = await sign_in(username)
    assert response.status_code == 200
    return response.json()["access_token"]


async def test_me_returns_username_and_permissions(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    token = await _token(sign_in, "alice")

    response = await client.get(ME_URL, headers=bearer(token))

    assert response.status_code == 200
    assert response.json() == {
        "username": "alice",
        "permissions": ["collections:manage", "reviews:write", "users:me"],
    }


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="no-token"),
        pytest.param(bearer("not-a-jwt"), id="garbage-token"),
    ],
)
async def test_me_without_valid_token_returns_unauthorized(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    response = await client.get(ME_URL, headers=headers)

    assert response.status_code == 401


async def test_me_with_token_of_unknown_user_returns_unauthorized(
    client: httpx.AsyncClient,
) -> None:
    token = create_access_token(
        {"sub": "ghost"},
        secret_key=_JWT.secret_key,
        algorithm=_JWT.algorithm,
        ttl_seconds=60,
    )

    response = await client.get(ME_URL, headers=bearer(token))

    assert response.status_code == 401


async def test_me_of_user_deactivated_after_sign_in_returns_forbidden(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    create_user: CreateUser,
    sign_in: SignIn,
) -> None:
    user = await create_user("alice")
    token = await _token(sign_in, "alice")

    user.is_active = False
    await db_session.flush()
    response = await client.get(ME_URL, headers=bearer(token))

    assert response.status_code == 403


async def test_me_without_required_permission_returns_forbidden(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("no_roles", roles=())
    token = await _token(sign_in, "no_roles")

    response = await client.get(ME_URL, headers=bearer(token))

    assert response.status_code == 403
