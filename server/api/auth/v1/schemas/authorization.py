from typing import Self

from pydantic import BaseModel

from server.models.permissions import PermissionModel
from server.models.roles import RoleModel


class PermissionResponseModel(BaseModel):
    code: str
    description: str

    @classmethod
    def from_model(cls, permission: PermissionModel) -> Self:
        return cls(code=permission.code, description=permission.description)


class RoleResponseModel(BaseModel):
    name: str
    description: str
    permissions: list[str]

    @classmethod
    def from_model(cls, role: RoleModel) -> Self:
        return cls(
            name=role.name,
            description=role.description,
            permissions=sorted(p.code for p in role.permissions),
        )
