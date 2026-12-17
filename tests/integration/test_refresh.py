import httpx
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.lib.contrib.datetime import nowutc
from server.models.tokens import RefreshTokenModel
from tests.integration.helpers import CreateUser, SignIn, bearer


async def _refresh(client: httpx.AsyncClient, refresh_token: str) -> httpx.Response:
    return await client.post(
        "/auth/v1/token/refresh", data={"refresh_token": refresh_token}
    )


async def test_refresh_returns_new_working_pair(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    first = (await sign_in("alice")).json()

    response = await _refresh(client, first["refresh_token"])

    assert response.status_code == 200
    second = response.json()
    assert second["refresh_token"] != first["refresh_token"]
    me = await client.get("/users/v1/me", headers=bearer(second["access_token"]))
    assert me.status_code == 200


async def test_refresh_token_reuse_revokes_all_user_tokens(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")
    first = (await sign_in("alice")).json()
    second = (await _refresh(client, first["refresh_token"])).json()

    reuse = await _refresh(client, first["refresh_token"])

    assert reuse.status_code == 401
    # Повторное использование отзывает и токен, выданный при ротации
    assert (await _refresh(client, second["refresh_token"])).status_code == 401


async def test_refresh_with_unknown_token_returns_unauthorized(
    client: httpx.AsyncClient,
) -> None:
    response = await _refresh(client, "not-a-real-token")

    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"


async def test_refresh_with_expired_token_returns_unauthorized(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    create_user: CreateUser,
    sign_in: SignIn,
) -> None:
    user = await create_user("alice")
    tokens = (await sign_in("alice")).json()
    await db_session.execute(
        update(RefreshTokenModel)
        .where(RefreshTokenModel.user_id == user.user_id)
        .values(expires_at=nowutc())
    )

    response = await _refresh(client, tokens["refresh_token"])

    assert response.status_code == 401


async def test_refresh_for_deactivated_user_returns_unauthorized(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    create_user: CreateUser,
    sign_in: SignIn,
) -> None:
    user = await create_user("alice")
    tokens = (await sign_in("alice")).json()
    user.is_active = False
    await db_session.flush()

    response = await _refresh(client, tokens["refresh_token"])

    assert response.status_code == 401
