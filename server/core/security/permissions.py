from enum import Enum, unique
from typing import NamedTuple


class PermissionData(NamedTuple):
    key: str
    description: str | None = None


@unique
class Permissions(Enum):
    users_me = PermissionData("users:me", "Получение пользователем информации о себе")
    users_list = PermissionData("users:list", "Получение списка пользователей")
    users_read = PermissionData(
        "users:read", "Получение информации о пользователе и его правах"
    )
    users_deactivate = PermissionData(
        "users:deactivate", "Деактивация и повторная активация пользователя"
    )
    users_roles = PermissionData("users:roles", "Назначение ролей пользователю")
    users_sessions = PermissionData(
        "users:sessions", "Завершение всех сессий пользователя"
    )
    roles_list = PermissionData("roles:list", "Получение списка ролей")
    permissions_list = PermissionData("permissions:list", "Получение списка прав")
    books_write = PermissionData(
        "books:write", "Добавление, изменение и удаление книг"
    )
    collections_manage = PermissionData(
        "collections:manage", "Создание и изменение своих коллекций"
    )
    reviews_write = PermissionData("reviews:write", "Оценка книг и отзывы на них")
    reviews_moderate = PermissionData(
        "reviews:moderate", "Изменение и удаление чужих отзывов"
    )

    @classmethod
    def as_dict(cls) -> dict[str, str]:
        return {p.value.key: p.value.description for p in cls.__members__.values()}  # type: ignore

    def __str__(self) -> str:
        return self.value.key
