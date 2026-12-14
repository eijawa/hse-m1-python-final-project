from copy import deepcopy
from datetime import UTC, datetime, timedelta

import jwt


def create_access_token(
    data: dict, *, secret_key: str, algorithm: str, ttl_seconds: int
) -> str:
    data_ = deepcopy(data)

    data_["exp"] = datetime.now(UTC) + timedelta(seconds=ttl_seconds)

    return jwt.encode(data_, secret_key, algorithm)


def decode_access_token(token: str, *, secret_key: str, algorithm: str):
    return jwt.decode(
        token, secret_key, algorithms=[algorithm], options={"require": ["exp", "sub"]}
    )
