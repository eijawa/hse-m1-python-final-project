import jwt
import pytest

from server.core.security.tokens import create_access_token, decode_access_token

SECRET_KEY = "unit-test-secret-key-0123456789abcdef"
ALGORITHM = "HS256"


def test_create_and_decode_returns_subject() -> None:
    token = create_access_token(
        {"sub": "alice"}, secret_key=SECRET_KEY, algorithm=ALGORITHM, ttl_seconds=60
    )

    payload = decode_access_token(token, secret_key=SECRET_KEY, algorithm=ALGORITHM)

    assert payload["sub"] == "alice"


def test_expired_token_is_rejected() -> None:
    token = create_access_token(
        {"sub": "alice"}, secret_key=SECRET_KEY, algorithm=ALGORITHM, ttl_seconds=-1
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token, secret_key=SECRET_KEY, algorithm=ALGORITHM)


def test_token_signed_with_other_key_is_rejected() -> None:
    token = create_access_token(
        {"sub": "alice"},
        secret_key="another-secret-key-0123456789abcdef",
        algorithm=ALGORITHM,
        ttl_seconds=60,
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token, secret_key=SECRET_KEY, algorithm=ALGORITHM)


def test_token_without_subject_is_rejected() -> None:
    token = create_access_token(
        {}, secret_key=SECRET_KEY, algorithm=ALGORITHM, ttl_seconds=60
    )

    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(token, secret_key=SECRET_KEY, algorithm=ALGORITHM)
