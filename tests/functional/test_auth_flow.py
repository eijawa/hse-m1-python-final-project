import logging
from uuid import uuid4

import httpx

logger = logging.getLogger("functional")

# Функциональные тесты пишут в базу запущенного сервера без отката,
# поэтому каждый прогон создаёт пользователя с уникальным логином.
PASSWORD = "functional-password"


def _unique_username() -> str:
    return f"ft_{uuid4().hex[:12]}"


def _sign_up(client: httpx.Client, username: str) -> httpx.Response:
    return client.post(
        "/auth/v1/sign-up",
        data={"username": username, "password": PASSWORD, "repeatedPassword": PASSWORD},
    )


def test_sign_up_sign_in_and_get_me(client: httpx.Client) -> None:
    username = _unique_username()

    logger.info("Шаг 1/3: регистрация пользователя %s", username)
    sign_up = _sign_up(client, username)
    assert sign_up.status_code == 201

    logger.info("Шаг 2/3: вход пользователя %s", username)
    sign_in = client.post("/auth/v1/sign-in", data={"username": username, "password": PASSWORD})
    assert sign_in.status_code == 200
    token = sign_in.json()["access_token"]

    logger.info("Шаг 3/3: получение профиля через /me")
    me = client.get("/users/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == username


def test_sign_in_with_wrong_password_returns_unauthorized(client: httpx.Client) -> None:
    username = _unique_username()

    logger.info("Шаг 1/2: регистрация пользователя %s", username)
    assert _sign_up(client, username).status_code == 201

    logger.info("Шаг 2/2: вход пользователя %s с неверным паролем", username)
    response = client.post(
        "/auth/v1/sign-in", data={"username": username, "password": "wrong-password"}
    )

    assert response.status_code == 401
