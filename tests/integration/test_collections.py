import httpx
import pytest

from server.core.security.default_roles import DEFAULT_EDITOR_ROLE_NAME
from server.services.collections import DEFAULT_COLLECTION_NAME
from tests.integration.helpers import CreateUser, SignIn, bearer, issue_tokens

URL = "/collections/v1"


async def _headers(create_user: CreateUser, sign_in: SignIn, username: str, **kw) -> dict[str, str]:
    await create_user(username, **kw)
    return bearer((await issue_tokens(sign_in, username))["access_token"])


@pytest.fixture
async def alice(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    return await _headers(create_user, sign_in, "alice")


@pytest.fixture
async def bob(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    return await _headers(create_user, sign_in, "bob")


@pytest.fixture
async def book_ids(create_user: CreateUser, sign_in: SignIn, client: httpx.AsyncClient) -> list[int]:
    """Три книги в каталоге, добавленные редактором."""
    editor = await _headers(create_user, sign_in, "editor", roles=(DEFAULT_EDITOR_ROLE_NAME,))
    ids = []
    for title in ("A", "B", "C"):
        response = await client.post(
            "/books/v1", json={"title": title, "author": "X"}, headers=editor
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
    return ids


async def _create(client: httpx.AsyncClient, headers: dict[str, str], name: str, **fields: object) -> dict:
    response = await client.post(URL, json={"name": name, **fields}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def _favorites(client: httpx.AsyncClient, headers: dict[str, str]) -> dict:
    response = await client.get(URL, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()[0]


async def test_new_user_has_private_favorites(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    response = await client.get(URL, headers=alice)

    assert response.status_code == 200
    [favorites] = response.json()
    assert favorites["name"] == DEFAULT_COLLECTION_NAME
    assert favorites["owner"] == "alice"
    assert favorites["is_default"] is True
    assert favorites["is_public"] is False
    assert favorites["books_count"] == 0


async def test_create_collection(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    created = await _create(client, alice, "  Фантастика  ", is_public=True)

    assert created["name"] == "Фантастика"
    assert created["is_public"] is True
    assert created["is_default"] is False
    names = [c["name"] for c in (await client.get(URL, headers=alice)).json()]
    assert names == [DEFAULT_COLLECTION_NAME, "Фантастика"]


async def test_create_collection_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.post(URL, json={"name": "X"})

    assert response.status_code == 401


@pytest.mark.parametrize("name", ["фантастика", "ИЗБРАННОЕ"])
async def test_collection_name_is_unique_per_owner_ignoring_case(
    client: httpx.AsyncClient, alice: dict[str, str], bob: dict[str, str], name: str
) -> None:
    await _create(client, alice, "Фантастика")

    response = await client.post(URL, json={"name": name}, headers=alice)

    assert response.status_code == 409
    # У другого пользователя то же название свободно
    await _create(client, bob, "Фантастика")


async def test_rename_to_taken_name_returns_conflict(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    await _create(client, alice, "Фантастика")
    other = await _create(client, alice, "Детективы")

    response = await client.patch(f"{URL}/{other['id']}", json={"name": "фантастика"}, headers=alice)

    assert response.status_code == 409


async def test_update_collection(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    created = await _create(client, alice, "Фантастика")
    url = f"{URL}/{created['id']}"

    renamed = await client.patch(url, json={"name": "Фэнтези", "is_public": True}, headers=alice)
    closed = await client.patch(url, json={"is_public": False}, headers=alice)
    # Смена регистра своего же названия не считается конфликтом
    recased = await client.patch(url, json={"name": "ФЭНТЕЗИ"}, headers=alice)

    assert renamed.status_code == 200
    assert (renamed.json()["name"], renamed.json()["is_public"]) == ("Фэнтези", True)
    assert closed.json()["is_public"] is False
    assert recased.json()["name"] == "ФЭНТЕЗИ"


@pytest.mark.parametrize("body", [{}, {"name": None}, {"is_public": None}, {"name": " "}])
async def test_update_collection_rejects_empty_or_null(
    client: httpx.AsyncClient, alice: dict[str, str], body: dict
) -> None:
    created = await _create(client, alice, "Фантастика")

    response = await client.patch(f"{URL}/{created['id']}", json=body, headers=alice)

    assert response.status_code == 422


@pytest.mark.parametrize("body", [{"name": "Другое"}, {"is_public": True}])
async def test_favorites_cannot_be_changed(client: httpx.AsyncClient, alice: dict[str, str], body: dict) -> None:
    favorites = await _favorites(client, alice)

    response = await client.patch(f"{URL}/{favorites['id']}", json=body, headers=alice)

    assert response.status_code == 409


async def test_favorites_cannot_be_deleted(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    favorites = await _favorites(client, alice)

    response = await client.delete(f"{URL}/{favorites['id']}", headers=alice)

    assert response.status_code == 409


async def test_delete_collection_keeps_books_in_catalog(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    created = await _create(client, alice, "Фантастика")
    url = f"{URL}/{created['id']}"
    await client.put(f"{url}/books/{book_ids[0]}", headers=alice)

    response = await client.delete(url, headers=alice)

    assert response.status_code == 204
    assert (await client.get(url, headers=alice)).status_code == 404
    assert (await client.get(f"/books/v1/{book_ids[0]}")).status_code == 200


async def test_private_collection_hidden_from_others(
    client: httpx.AsyncClient, alice: dict[str, str], bob: dict[str, str]
) -> None:
    created = await _create(client, alice, "Секрет")
    url = f"{URL}/{created['id']}"

    assert (await client.get(url, headers=alice)).status_code == 200
    for headers in (bob, {}):
        assert (await client.get(url, headers=headers)).status_code == 404
        assert (await client.get(f"{url}/books", headers=headers)).status_code == 404


async def test_public_collection_visible_to_everyone(
    client: httpx.AsyncClient, alice: dict[str, str], bob: dict[str, str]
) -> None:
    created = await _create(client, alice, "Для всех", is_public=True)
    url = f"{URL}/{created['id']}"

    for headers in (bob, {}):
        response = await client.get(url, headers=headers)
        assert response.status_code == 200
        assert response.json()["owner"] == "alice"
        assert (await client.get(f"{url}/books", headers=headers)).status_code == 200


async def test_invalid_token_on_public_route_returns_401(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    created = await _create(client, alice, "Для всех", is_public=True)

    response = await client.get(f"{URL}/{created['id']}", headers=bearer("broken"))

    assert response.status_code == 401


async def test_user_public_collections(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    await _create(client, alice, "Секрет")
    await _create(client, alice, "Для всех", is_public=True)

    response = await client.get(f"{URL}/@alice")

    assert response.status_code == 200
    assert [c["name"] for c in response.json()] == ["Для всех"]


async def test_unknown_user_public_collections_returns_404(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{URL}/@nobody")

    assert response.status_code == 404


async def test_others_cannot_modify_public_collection(
    client: httpx.AsyncClient, alice: dict[str, str], bob: dict[str, str], book_ids: list[int]
) -> None:
    created = await _create(client, alice, "Для всех", is_public=True)
    url = f"{URL}/{created['id']}"

    assert (await client.patch(url, json={"name": "Моё"}, headers=bob)).status_code == 404
    assert (await client.delete(url, headers=bob)).status_code == 404
    assert (await client.put(f"{url}/books/{book_ids[0]}", headers=bob)).status_code == 404


async def test_add_and_remove_books(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    favorites = await _favorites(client, alice)
    url = f"{URL}/{favorites['id']}"

    for book_id in (book_ids[1], book_ids[0], book_ids[1]):
        assert (await client.put(f"{url}/books/{book_id}", headers=alice)).status_code == 204

    listing = (await client.get(f"{url}/books", headers=alice)).json()
    assert [b["id"] for b in listing["items"]] == [book_ids[1], book_ids[0]]
    assert listing["total"] == 2
    assert (await client.get(url, headers=alice)).json()["books_count"] == 2

    assert (await client.delete(f"{url}/books/{book_ids[1]}", headers=alice)).status_code == 204
    again = await client.delete(f"{url}/books/{book_ids[1]}", headers=alice)
    assert again.status_code == 404
    assert again.json()["detail"] == "Книги нет в коллекции"


async def test_collection_books_paginate(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    favorites = await _favorites(client, alice)
    url = f"{URL}/{favorites['id']}"
    for book_id in book_ids:
        await client.put(f"{url}/books/{book_id}", headers=alice)

    body = (await client.get(f"{url}/books", params={"limit": 1, "offset": 1}, headers=alice)).json()

    assert [b["id"] for b in body["items"]] == [book_ids[1]]
    assert body["total"] == 3


async def test_add_missing_book_returns_404(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    favorites = await _favorites(client, alice)

    response = await client.put(f"{URL}/{favorites['id']}/books/999999", headers=alice)

    assert response.status_code == 404
    assert response.json()["detail"] == "Книга не найдена"


async def test_hidden_book_disappears_from_collection(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    sign_in: SignIn,
    alice: dict[str, str],
    book_ids: list[int],
) -> None:
    editor = bearer((await issue_tokens(sign_in, "editor"))["access_token"])
    favorites = await _favorites(client, alice)
    url = f"{URL}/{favorites['id']}"
    for book_id in book_ids[:2]:
        await client.put(f"{url}/books/{book_id}", headers=alice)

    await client.delete(f"/books/v1/{book_ids[0]}", headers=editor)

    listing = (await client.get(f"{url}/books", headers=alice)).json()
    assert [b["id"] for b in listing["items"]] == [book_ids[1]]
    assert listing["total"] == 1
    assert (await _favorites(client, alice))["books_count"] == 1
    # Скрытую книгу больше нельзя добавить
    response = await client.put(f"{url}/books/{book_ids[0]}", headers=alice)
    assert response.status_code == 404
