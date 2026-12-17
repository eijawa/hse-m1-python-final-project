import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.security.default_roles import DEFAULT_USER_ROLE_NAME
from server.repositories.collections import CollectionsRepository
from server.repositories.users import UsersRepository
from server.services.collections import DEFAULT_COLLECTION_NAME
from tests.integration.helpers import DEFAULT_PASSWORD, CreateUser

SIGN_UP_URL = "/auth/v1/sign-up"


def _form(username: str, password: str = DEFAULT_PASSWORD, repeated: str | None = None) -> dict[str, str]:
    return {
        "username": username,
        "password": password,
        "repeatedPassword": password if repeated is None else repeated,
    }


async def test_sign_up_creates_user_with_default_role(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    response = await client.post(SIGN_UP_URL, data=_form("new_user"))

    assert response.status_code == 201
    user = await UsersRepository(db_session).get_with_roles(username="new_user")
    assert user is not None
    assert [role.name for role in user.roles] == [DEFAULT_USER_ROLE_NAME]

    rows = await CollectionsRepository(db_session).list_by_owner(
        user.user_id, public_only=False
    )
    assert [(c.name, c.is_default, c.is_public) for c, _ in rows] == [
        (DEFAULT_COLLECTION_NAME, True, False)
    ]


async def test_sign_up_with_taken_username_returns_conflict(
    client: httpx.AsyncClient, create_user: CreateUser
) -> None:
    await create_user("taken_user")

    response = await client.post(SIGN_UP_URL, data=_form("taken_user"))

    assert response.status_code == 409


async def test_sign_up_with_mismatched_passwords_returns_unprocessable(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        SIGN_UP_URL, data=_form("new_user", repeated=DEFAULT_PASSWORD + "x")
    )

    assert response.status_code == 422
