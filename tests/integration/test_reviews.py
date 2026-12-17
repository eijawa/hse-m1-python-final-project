import httpx
import pytest

from server.api.books.v1.schemas.reviews import REVIEW_TEXT_MAX_LENGTH
from server.core.security.default_roles import (
    DEFAULT_ADMIN_ROLE_NAME,
    DEFAULT_EDITOR_ROLE_NAME,
)
from tests.integration.helpers import CreateUser, SignIn, bearer, issue_tokens

BOOKS_URL = "/books/v1"


def _reviews_url(book_id: int) -> str:
    return f"{BOOKS_URL}/{book_id}/reviews"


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
async def admin(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    return await _headers(create_user, sign_in, "root", roles=(DEFAULT_ADMIN_ROLE_NAME,))


@pytest.fixture
async def editor(create_user: CreateUser, sign_in: SignIn) -> dict[str, str]:
    return await _headers(create_user, sign_in, "editor", roles=(DEFAULT_EDITOR_ROLE_NAME,))


@pytest.fixture
async def book_ids(client: httpx.AsyncClient, editor: dict[str, str]) -> list[int]:
    """Две книги в каталоге, добавленные редактором."""
    ids = []
    for title in ("A", "B"):
        response = await client.post(
            BOOKS_URL, json={"title": title, "author": "X"}, headers=editor
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
    return ids


async def _review(
    client: httpx.AsyncClient, headers: dict[str, str], book_id: int, **fields: object
) -> dict:
    response = await client.post(_reviews_url(book_id), json=fields, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_review_with_text(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5, text="  Отлично  ")

    assert review["book_id"] == book_ids[0]
    assert review["author"] == "alice"
    assert review["rating"] == 5
    assert review["text"] == "Отлично"
    assert review["created_at"] == review["modified_at"]


@pytest.mark.parametrize("fields", [{"rating": 3}, {"rating": 3, "text": "   "}])
async def test_create_review_without_text(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int], fields: dict
) -> None:
    review = await _review(client, alice, book_ids[0], **fields)

    assert review["text"] is None


async def test_editor_can_review(
    client: httpx.AsyncClient, editor: dict[str, str], book_ids: list[int]
) -> None:
    await _review(client, editor, book_ids[0], rating=4)


@pytest.mark.parametrize(
    "body",
    [
        {"rating": 0},
        {"rating": 6},
        {"text": "Без оценки"},
        {"rating": None},
        {"rating": 3, "text": "x" * (REVIEW_TEXT_MAX_LENGTH + 1)},
    ],
)
async def test_create_review_validation(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int], body: dict
) -> None:
    response = await client.post(_reviews_url(book_ids[0]), json=body, headers=alice)

    assert response.status_code == 422


async def test_one_review_per_book(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    await _review(client, alice, book_ids[0], rating=5)

    response = await client.post(
        _reviews_url(book_ids[0]), json={"rating": 1}, headers=alice
    )
    assert response.status_code == 409

    # На другую книгу можно
    await _review(client, alice, book_ids[1], rating=1)


async def test_create_review_requires_auth(
    client: httpx.AsyncClient, book_ids: list[int]
) -> None:
    response = await client.post(_reviews_url(book_ids[0]), json={"rating": 5})

    assert response.status_code == 401


async def test_anonymous_reads_reviews_newest_first(
    client: httpx.AsyncClient,
    alice: dict[str, str],
    bob: dict[str, str],
    book_ids: list[int],
) -> None:
    await _review(client, alice, book_ids[0], rating=5)
    await _review(client, bob, book_ids[0], rating=2, text="Скучно")

    response = await client.get(_reviews_url(book_ids[0]))

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [r["author"] for r in body["items"]] == ["bob", "alice"]

    page = (await client.get(_reviews_url(book_ids[0]), params={"limit": 1, "offset": 1})).json()
    assert [r["author"] for r in page["items"]] == ["alice"]
    assert page["total"] == 2


async def test_reviews_of_missing_book(client: httpx.AsyncClient, alice: dict[str, str]) -> None:
    assert (await client.get(_reviews_url(999_999))).status_code == 404

    response = await client.post(_reviews_url(999_999), json={"rating": 5}, headers=alice)
    assert response.status_code == 404


async def test_reviews_of_hidden_book(
    client: httpx.AsyncClient,
    alice: dict[str, str],
    editor: dict[str, str],
    admin: dict[str, str],
    book_ids: list[int],
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5)
    response = await client.delete(f"{BOOKS_URL}/{book_ids[0]}", headers=editor)
    assert response.status_code == 204

    url = _reviews_url(book_ids[0])
    assert (await client.get(url)).status_code == 404
    assert (await client.post(url, json={"rating": 1}, headers=editor)).status_code == 404
    response = await client.patch(f"{url}/{review['id']}", json={"rating": 1}, headers=admin)
    assert response.status_code == 404


async def test_author_cannot_change_or_delete_own_review(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5)
    url = f"{_reviews_url(book_ids[0])}/{review['id']}"

    assert (await client.patch(url, json={"rating": 1}, headers=alice)).status_code == 403
    assert (await client.delete(url, headers=alice)).status_code == 403


async def test_editor_cannot_moderate(
    client: httpx.AsyncClient, alice: dict[str, str], editor: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5)
    url = f"{_reviews_url(book_ids[0])}/{review['id']}"

    assert (await client.patch(url, json={"rating": 1}, headers=editor)).status_code == 403
    assert (await client.delete(url, headers=editor)).status_code == 403


async def test_admin_updates_review(
    client: httpx.AsyncClient, alice: dict[str, str], admin: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5, text="Мат")
    url = f"{_reviews_url(book_ids[0])}/{review['id']}"

    response = await client.patch(url, json={"rating": 4, "text": "Хорошо"}, headers=admin)
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["rating"] == 4
    assert updated["text"] == "Хорошо"
    assert updated["author"] == "alice"
    assert updated["modified_at"] > updated["created_at"]

    response = await client.patch(url, json={"text": None}, headers=admin)
    assert response.status_code == 200
    assert response.json()["text"] is None
    assert response.json()["rating"] == 4


@pytest.mark.parametrize("body", [{}, {"rating": None}, {"rating": 6}])
async def test_admin_update_validation(
    client: httpx.AsyncClient,
    alice: dict[str, str],
    admin: dict[str, str],
    book_ids: list[int],
    body: dict,
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5)
    url = f"{_reviews_url(book_ids[0])}/{review['id']}"

    assert (await client.patch(url, json=body, headers=admin)).status_code == 422


async def test_admin_deletes_review_and_author_writes_again(
    client: httpx.AsyncClient, alice: dict[str, str], admin: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=1)
    url = f"{_reviews_url(book_ids[0])}/{review['id']}"

    assert (await client.delete(url, headers=admin)).status_code == 204
    assert (await client.delete(url, headers=admin)).status_code == 404
    assert (await client.get(_reviews_url(book_ids[0]))).json()["total"] == 0

    await _review(client, alice, book_ids[0], rating=4)


async def test_review_of_other_book_not_found(
    client: httpx.AsyncClient, alice: dict[str, str], admin: dict[str, str], book_ids: list[int]
) -> None:
    review = await _review(client, alice, book_ids[0], rating=5)
    url = f"{_reviews_url(book_ids[1])}/{review['id']}"

    assert (await client.patch(url, json={"rating": 1}, headers=admin)).status_code == 404
    assert (await client.delete(url, headers=admin)).status_code == 404


async def test_book_rating_in_card_and_catalog(
    client: httpx.AsyncClient,
    alice: dict[str, str],
    bob: dict[str, str],
    book_ids: list[int],
) -> None:
    await _review(client, alice, book_ids[0], rating=4)
    await _review(client, bob, book_ids[0], rating=5)

    card = (await client.get(f"{BOOKS_URL}/{book_ids[0]}")).json()
    assert card["rating_avg"] == 4.5
    assert card["ratings_count"] == 2

    catalog = {b["id"]: b for b in (await client.get(BOOKS_URL)).json()["items"]}
    assert (catalog[book_ids[0]]["rating_avg"], catalog[book_ids[0]]["ratings_count"]) == (4.5, 2)
    assert (catalog[book_ids[1]]["rating_avg"], catalog[book_ids[1]]["ratings_count"]) == (None, 0)


async def test_rating_avg_is_rounded(
    client: httpx.AsyncClient,
    alice: dict[str, str],
    bob: dict[str, str],
    editor: dict[str, str],
    book_ids: list[int],
) -> None:
    for headers, rating in ((alice, 5), (bob, 5), (editor, 4)):
        await _review(client, headers, book_ids[0], rating=rating)

    card = (await client.get(f"{BOOKS_URL}/{book_ids[0]}")).json()
    assert card["rating_avg"] == 4.67


async def test_book_rating_in_collection_books(
    client: httpx.AsyncClient, alice: dict[str, str], book_ids: list[int]
) -> None:
    await _review(client, alice, book_ids[0], rating=3)
    favorites = (await client.get("/collections/v1", headers=alice)).json()[0]
    url = f"/collections/v1/{favorites['id']}/books"
    response = await client.put(f"{url}/{book_ids[0]}", headers=alice)
    assert response.status_code == 204

    [book] = (await client.get(url, headers=alice)).json()["items"]
    assert (book["rating_avg"], book["ratings_count"]) == (3.0, 1)
