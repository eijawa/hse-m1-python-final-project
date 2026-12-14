from typing import Annotated

from server.api.deps import require
from server.api.users.v1.router import router
from server.api.users.v1.schemas.self import SelfUserResponseModel
from server.core.security.permissions import Permissions
from server.models.users import UserModel


@router.get("/me", response_model=SelfUserResponseModel)
async def get_me(user: Annotated[UserModel, require(Permissions.users_me)]):
    return {"username": user.username, "permissions": user.permission_codes}
