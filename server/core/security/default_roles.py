from dataclasses import dataclass, field

from server.core.security.permissions import Permissions


@dataclass
class StaticRole:
    name: str
    description: str = field(default="")
    permissions: list[Permissions] = field(default_factory=list)

DEFAULT_USER_ROLE_NAME = "default"
DEFAULT_ADMIN_ROLE_NAME = "admin"
DEFAULT_EDITOR_ROLE_NAME = "editor"

DEFAULT_ROLES: list[StaticRole] = [
    StaticRole(
        name=DEFAULT_USER_ROLE_NAME,
        description="Базовый пользователь",
        permissions=[
            Permissions.users_me,
            Permissions.collections_manage,
            Permissions.reviews_write,
        ],
    ),
    StaticRole(
        name=DEFAULT_EDITOR_ROLE_NAME,
        description="Редактор каталога книг",
        permissions=[
            Permissions.users_me,
            Permissions.collections_manage,
            Permissions.books_write,
            Permissions.reviews_write,
        ],
    ),
    StaticRole(
        name=DEFAULT_ADMIN_ROLE_NAME,
        description="Администратор",
        permissions=list(Permissions)
    )
]
