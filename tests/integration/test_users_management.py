import httpx
import pytest

from server.core.security.default_roles import (
    DEFAULT_ADMIN_ROLE_NAME,
    DEFAULT_USER_ROLE_NAME,
)
from tests.integration.helpers import CreateUser, SignIn, bearer, issue_tokens, refresh


@pytest.fixture
async def admin_headers(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    await create_user("root", roles=(DEFAULT_ADMIN_ROLE_NAME,))
    return bearer((await issue_tokens(sign_in, "root"))["access_token"])


async def test_list_users_paginates_in_registration_order(
    client: httpx.AsyncClient, create_user: CreateUser, admin_headers: dict[str, str]
) -> None:
    await create_user("alice")
    await create_user("bob")

    response = await client.get(
        "/users/v1", params={"limit": 2, "offset": 1}, headers=admin_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [u["username"] for u in body["items"]] == ["alice", "bob"]
    assert body["items"][0]["roles"] == [DEFAULT_USER_ROLE_NAME]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
async def test_list_users_rejects_invalid_pagination(
    client: httpx.AsyncClient, admin_headers: dict[str, str], params: dict
) -> None:
    response = await client.get("/users/v1", params=params, headers=admin_headers)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", "/users/v1"),
        ("GET", "/users/v1/@bob"),
        ("GET", "/users/v1/@bob/permissions"),
        ("PUT", "/users/v1/@bob/roles"),
        ("POST", "/users/v1/@bob/deactivate"),
        ("POST", "/users/v1/@bob/reactivate"),
        ("DELETE", "/users/v1/@bob/sessions"),
    ],
)
async def test_management_routes_forbidden_for_default_user(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    sign_in: SignIn,
    method: str,
    url: str,
) -> None:
    await create_user("alice")
    await create_user("bob")
    headers = bearer((await issue_tokens(sign_in, "alice"))["access_token"])

    response = await client.request(method, url, headers=headers, json={"roles": []})

    assert response.status_code == 403


async def test_get_user_by_username(
    client: httpx.AsyncClient, create_user: CreateUser, admin_headers: dict[str, str]
) -> None:
    await create_user("alice")

    response = await client.get("/users/v1/@alice", headers=admin_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "alice"
    assert body["is_active"] is True
    assert body["roles"] == [DEFAULT_USER_ROLE_NAME]
    assert body["last_login_at"] is None


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", "/users/v1/@ghost"),
        ("GET", "/users/v1/@ghost/permissions"),
        ("PUT", "/users/v1/@ghost/roles"),
        ("POST", "/users/v1/@ghost/deactivate"),
        ("DELETE", "/users/v1/@ghost/sessions"),
    ],
)
async def test_unknown_user_returns_not_found(
    client: httpx.AsyncClient, admin_headers: dict[str, str], method: str, url: str
) -> None:
    response = await client.request(
        method, url, headers=admin_headers, json={"roles": []}
    )

    assert response.status_code == 404


async def test_get_user_permissions(
    client: httpx.AsyncClient, create_user: CreateUser, admin_headers: dict[str, str]
) -> None:
    await create_user("alice")

    response = await client.get("/users/v1/@alice/permissions", headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {
        "username": "alice",
        "permissions": ["collections:manage", "reviews:write", "users:me"],
    }


async def test_set_roles_replaces_roles_and_grants_permissions(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    sign_in: SignIn,
    admin_headers: dict[str, str],
) -> None:
    await create_user("alice")

    response = await client.put(
        "/users/v1/@alice/roles",
        json={"roles": [DEFAULT_ADMIN_ROLE_NAME]},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["roles"] == [DEFAULT_ADMIN_ROLE_NAME]
    alice_headers = bearer((await issue_tokens(sign_in, "alice"))["access_token"])
    assert (await client.get("/users/v1", headers=alice_headers)).status_code == 200


async def test_set_unknown_role_returns_unprocessable(
    client: httpx.AsyncClient, create_user: CreateUser, admin_headers: dict[str, str]
) -> None:
    await create_user("alice")

    response = await client.put(
        "/users/v1/@alice/roles", json={"roles": ["wizard"]}, headers=admin_headers
    )

    assert response.status_code == 422
    assert "wizard" in response.json()["detail"]


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("PUT", "/users/v1/@root/roles"),
        ("POST", "/users/v1/@root/deactivate"),
    ],
)
async def test_admin_cannot_change_own_access(
    client: httpx.AsyncClient, admin_headers: dict[str, str], method: str, url: str
) -> None:
    response = await client.request(
        method, url, headers=admin_headers, json={"roles": []}
    )

    assert response.status_code == 409


async def test_deactivate_revokes_sessions_and_reactivate_restores_access(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    sign_in: SignIn,
    admin_headers: dict[str, str],
) -> None:
    await create_user("alice")
    tokens = await issue_tokens(sign_in, "alice")

    deactivate = await client.post("/users/v1/@alice/deactivate", headers=admin_headers)

    assert deactivate.status_code == 204
    me = await client.get("/users/v1/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 403
    assert (await refresh(client, tokens["refresh_token"])).status_code == 401
    assert (await sign_in("alice")).status_code == 401

    reactivate = await client.post("/users/v1/@alice/reactivate", headers=admin_headers)

    assert reactivate.status_code == 204
    assert (await sign_in("alice")).status_code == 200


async def test_drop_user_sessions_revokes_refresh_tokens(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    sign_in: SignIn,
    admin_headers: dict[str, str],
) -> None:
    await create_user("alice")
    first = await issue_tokens(sign_in, "alice")
    second = await issue_tokens(sign_in, "alice")

    response = await client.delete("/users/v1/@alice/sessions", headers=admin_headers)

    assert response.status_code == 204
    for tokens in (first, second):
        assert (await refresh(client, tokens["refresh_token"])).status_code == 401
