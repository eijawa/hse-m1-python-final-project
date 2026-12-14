import server.models  # noqa: F401  # регистрирует все модели, чтобы разрешились связи по имени
from server.models.permissions import PermissionModel
from server.models.roles import RoleModel
from server.models.users import UserModel


def _role(name: str, *codes: str) -> RoleModel:
    return RoleModel(name=name, permissions=[PermissionModel(code=code) for code in codes])


def test_permission_codes_merges_roles_without_duplicates() -> None:
    user = UserModel(
        username="alice",
        roles=[_role("reader", "users:me", "books:read"), _role("editor", "users:me", "books:write")],
    )

    assert user.permission_codes == {"users:me", "books:read", "books:write"}


def test_permission_codes_is_empty_without_roles() -> None:
    user = UserModel(username="alice", roles=[])

    assert user.permission_codes == set()
