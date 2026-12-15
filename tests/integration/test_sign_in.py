from tests.integration.helpers import CreateUser, SignIn


async def test_sign_in_returns_bearer_token_and_updates_last_login(
    create_user: CreateUser, sign_in: SignIn
) -> None:
    user = await create_user("alice")
    assert user.last_login_at is None

    response = await sign_in("alice")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "Bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert user.last_login_at is not None


async def test_sign_in_failures_are_indistinguishable(
    create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("alice")

    wrong_password = await sign_in("alice", "wrong-password")
    unknown_user = await sign_in("ghost", "wrong-password")

    for response in (wrong_password, unknown_user):
        assert response.status_code == 401
        assert response.headers.get("WWW-Authenticate") == "Bearer"
    assert wrong_password.json() == unknown_user.json()


async def test_sign_in_inactive_user_returns_unauthorized(
    create_user: CreateUser, sign_in: SignIn
) -> None:
    await create_user("inactive", is_active=False)

    response = await sign_in("inactive")

    assert response.status_code == 401
