from datetime import datetime

import httpx
import pytest

from server.core.lib.contrib.datetime import nowutc
from server.core.security.default_roles import (
    DEFAULT_ADMIN_ROLE_NAME,
    DEFAULT_EDITOR_ROLE_NAME,
)
from tests.integration.helpers import CreateUser, SignIn, bearer, issue_tokens

BOOKS_URL = "/books/v1"

DUNE = {
    "title": "Дюна",
    "author": "Фрэнк Герберт",
    "published_year": 1965,
    "description": "Арракис",
}


@pytest.fixture
async def editor_headers(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    await create_user("editor", roles=(DEFAULT_EDITOR_ROLE_NAME,))
    return bearer((await issue_tokens(sign_in, "editor"))["access_token"])


@pytest.fixture
async def user_headers(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    await create_user("alice")
    return bearer((await issue_tokens(sign_in, "alice"))["access_token"])


async def _create(
    client: httpx.AsyncClient, headers: dict[str, str], **fields: object
) -> dict:
    response = await client.post(BOOKS_URL, json={**DUNE, **fields}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_editor_creates_book(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    book = await _create(client, editor_headers, title="  Дюна  ")

    assert book["title"] == "Дюна"
    assert {k: book[k] for k in DUNE} == DUNE
    assert book["created_at"] == book["modified_at"]


async def test_admin_creates_book(
    client: httpx.AsyncClient, create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("root", roles=(DEFAULT_ADMIN_ROLE_NAME,))
    headers = bearer((await issue_tokens(sign_in, "root"))["access_token"])

    await _create(client, headers)


async def test_create_book_forbidden_for_default_user(
    client: httpx.AsyncClient, user_headers: dict[str, str]
) -> None:
    response = await client.post(BOOKS_URL, json=DUNE, headers=user_headers)

    assert response.status_code == 403


async def test_create_book_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.post(BOOKS_URL, json=DUNE)

    assert response.status_code == 401


@pytest.mark.parametrize(
    "fields",
    [
        {"title": "   "},
        {"author": ""},
        {"title": "x" * 257},
        {"published_year": 0},
        {"published_year": nowutc().year + 1},
    ],
)
async def test_create_book_validates_fields(
    client: httpx.AsyncClient, editor_headers: dict[str, str], fields: dict
) -> None:
    response = await client.post(
        BOOKS_URL, json={**DUNE, **fields}, headers=editor_headers
    )

    assert response.status_code == 422


async def test_anonymous_reads_catalog(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    book = await _create(client, editor_headers)

    listing = await client.get(BOOKS_URL)
    card = await client.get(f"{BOOKS_URL}/{book['id']}")

    assert listing.status_code == 200
    assert [b["id"] for b in listing.json()["items"]] == [book["id"]]
    assert card.status_code == 200
    assert card.json() == book


async def test_get_missing_book_returns_404(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{BOOKS_URL}/999999")

    assert response.status_code == 404


async def test_list_books_paginates_in_creation_order(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    for title in ("A", "B", "C"):
        await _create(client, editor_headers, title=title)

    response = await client.get(BOOKS_URL, params={"limit": 2, "offset": 1})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [b["title"] for b in body["items"]] == ["B", "C"]
    assert (body["limit"], body["offset"]) == (2, 1)


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
async def test_list_books_rejects_invalid_pagination(
    client: httpx.AsyncClient, params: dict
) -> None:
    response = await client.get(BOOKS_URL, params=params)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("дЮн", ["Дюна"]),
        ("герберт", ["Дюна"]),
        ("100%", ["100% чистый код"]),
        ("_", []),
    ],
)
async def test_list_books_searches_title_and_author(
    client: httpx.AsyncClient,
    editor_headers: dict[str, str],
    q: str,
    expected: list[str],
) -> None:
    await _create(client, editor_headers)
    await _create(client, editor_headers, title="100% чистый код", author="Неизвестен")
    await _create(client, editor_headers, title="1000 рецептов", author="Повар")

    response = await client.get(BOOKS_URL, params={"q": q})

    assert response.status_code == 200
    body = response.json()
    assert [b["title"] for b in body["items"]] == expected
    assert body["total"] == len(expected)


async def test_update_book_changes_only_passed_fields(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    book = await _create(client, editor_headers)

    response = await client.patch(
        f"{BOOKS_URL}/{book['id']}",
        json={"title": "Дюна. Мессия", "published_year": None},
        headers=editor_headers,
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "Дюна. Мессия"
    assert updated["published_year"] is None
    assert updated["author"] == book["author"]
    assert updated["description"] == book["description"]
    assert datetime.fromisoformat(updated["modified_at"]) > datetime.fromisoformat(
        book["modified_at"]
    )


@pytest.mark.parametrize(
    "body", [{}, {"title": None}, {"author": None}, {"description": None}]
)
async def test_update_book_rejects_empty_or_null(
    client: httpx.AsyncClient, editor_headers: dict[str, str], body: dict
) -> None:
    book = await _create(client, editor_headers)

    response = await client.patch(
        f"{BOOKS_URL}/{book['id']}", json=body, headers=editor_headers
    )

    assert response.status_code == 422


async def test_update_book_forbidden_for_default_user(
    client: httpx.AsyncClient,
    editor_headers: dict[str, str],
    user_headers: dict[str, str],
) -> None:
    book = await _create(client, editor_headers)

    response = await client.patch(
        f"{BOOKS_URL}/{book['id']}", json={"title": "X"}, headers=user_headers
    )

    assert response.status_code == 403


async def test_update_missing_book_returns_404(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    response = await client.patch(
        f"{BOOKS_URL}/999999", json={"title": "X"}, headers=editor_headers
    )

    assert response.status_code == 404


async def test_deleted_book_is_hidden(
    client: httpx.AsyncClient, editor_headers: dict[str, str]
) -> None:
    kept = await _create(client, editor_headers, title="Остаётся")
    deleted = await _create(client, editor_headers)
    url = f"{BOOKS_URL}/{deleted['id']}"

    response = await client.delete(url, headers=editor_headers)
    assert response.status_code == 204

    listing = (await client.get(BOOKS_URL)).json()
    assert [b["id"] for b in listing["items"]] == [kept["id"]]
    assert listing["total"] == 1

    assert (await client.get(url)).status_code == 404
    patch = await client.patch(url, json={"title": "X"}, headers=editor_headers)
    assert patch.status_code == 404
    assert (await client.delete(url, headers=editor_headers)).status_code == 404


async def test_delete_book_forbidden_for_default_user(
    client: httpx.AsyncClient,
    editor_headers: dict[str, str],
    user_headers: dict[str, str],
) -> None:
    book = await _create(client, editor_headers)

    response = await client.delete(f"{BOOKS_URL}/{book['id']}", headers=user_headers)

    assert response.status_code == 403
