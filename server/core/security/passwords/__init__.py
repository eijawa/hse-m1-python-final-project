from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from server.core.security.passwords.managers import PHPasswordManager

_password_manager = PHPasswordManager(client=PasswordHash([Argon2Hasher()]))


def hash_password(password: str) -> str:
    return _password_manager.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_manager.verify(password, hashed)
