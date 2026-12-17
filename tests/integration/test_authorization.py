import httpx
import pytest

from server.core.security.default_roles import (
    DEFAULT_ADMIN_ROLE_NAME,
    DEFAULT_EDITOR_ROLE_NAME,
    DEFAULT_USER_ROLE_NAME,
)
from server.core.security.permissions import Permissions
from tests.integration.helpers import CreateUser, SignIn, bearer, issue_tokens

ALL_PERMISSION_CODES = sorted(p.value.key for p in Permissions)


@pytest.fixture
async def admin_headers(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    await create_user("root", roles=(DEFAULT_ADMIN_ROLE_NAME,))
    return bearer((await issue_tokens(sign_in, "root"))["access_token"])


async def test_list_roles_with_permissions(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get("/auth/v1/roles", headers=admin_headers)

    assert response.status_code == 200
    roles = {r["name"]: r["permissions"] for r in response.json()}
    assert roles[DEFAULT_USER_ROLE_NAME] == [
        "collections:manage",
        "reviews:write",
        "users:me",
    ]
    assert roles[DEFAULT_EDITOR_ROLE_NAME] == [
        "books:write",
        "collections:manage",
        "reviews:write",
        "users:me",
    ]
    # Синхронизация при старте выдаёт админу все права из кода
    assert roles[DEFAULT_ADMIN_ROLE_NAME] == ALL_PERMISSION_CODES


async def test_list_permissions_matches_code(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get("/auth/v1/permissions", headers=admin_headers)

    assert response.status_code == 200
    assert [p["code"] for p in response.json()] == ALL_PERMISSION_CODES


@pytest.mark.parametrize("url", ["/auth/v1/roles", "/auth/v1/permissions"])
async def test_directories_forbidden_for_default_user(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn, url: str
) -> None:
    await create_user("alice")
    headers = bearer((await issue_tokens(sign_in, "alice"))["access_token"])

    response = await client.get(url, headers=headers)

    assert response.status_code == 403
