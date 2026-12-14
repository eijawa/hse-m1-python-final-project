from abc import ABC
from functools import cached_property
from typing import Generic, TypeVar

from pwdlib import PasswordHash

_PH = TypeVar("_PH")


class PasswordManager(ABC, Generic[_PH]):
    def __init__(self, client: _PH, salt: str | bytes | None = None) -> None:
        self.__salt = salt

        self._client = client

    @cached_property
    def salt(self) -> bytes | None:
        if not self.__salt:
            return None

        if isinstance(self.__salt, str):
            self.__salt = self.__salt.encode("UTF-8")

        return self.__salt

    def hash(self, password: str) -> str:
        raise NotImplementedError

    def verify(self, password: str, hashed: str) -> bool:
        raise NotImplementedError


class PHPasswordManager(PasswordManager[PasswordHash]):
    def __init__(self, client: PasswordHash, salt: str | bytes | None = None) -> None:
        super().__init__(client=client, salt=salt)

    def hash(self, password: str) -> str:
        return self._client.hash(password, salt=self.salt)

    def verify(self, password: str, hashed: str) -> bool:
        return self._client.verify(password, hashed)
