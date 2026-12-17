from server.core.security.passwords import hash_password, verify_password


def test_password_verifies_against_own_hash_only() -> None:
    hashed = hash_password("correct-password")

    assert verify_password("correct-password", hashed)
    assert not verify_password("wrong-password", hashed)
