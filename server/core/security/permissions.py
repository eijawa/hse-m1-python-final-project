from enum import Enum, unique
from typing import NamedTuple


class PermissionData(NamedTuple):
    key: str
    description: str | None = None


@unique
class Permissions(Enum):
    users_me = PermissionData("users:me", "Получение пользователем информации о себе")
    users_list = PermissionData("users:list", "Получение списка пользователей")

    @classmethod
    def as_dict(cls) -> dict[str, str]:
        return {p.value.key: p.value.description for p in cls.__members__.values()}  # type: ignore

    def __str__(self) -> str:
        return self.value.key
