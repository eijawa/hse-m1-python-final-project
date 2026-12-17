from typing import Annotated

from fastapi import Depends, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_204_NO_CONTENT, HTTP_400_BAD_REQUEST

from server.api.deps import postgres, require
from server.api.users.v1.router import router
from server.api.users.v1.schemas.self import (
    ChangePasswordRequestForm,
    SelfUserResponseModel,
)
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.auth import AuthenticationError, AuthService


@router.get("/me", response_model=SelfUserResponseModel)
async def get_me(user: Annotated[UserModel, require(Permissions.users_me)]):
    return {"username": user.username, "permissions": user.permission_codes}


@router.patch("/me/password", status_code=HTTP_204_NO_CONTENT)
async def change_my_password(
    form_data: Annotated[ChangePasswordRequestForm, Form()],
    user: Annotated[UserModel, require(Permissions.users_me)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Меняет пароль и завершает все сессии пользователя.

    Выданные access-токены продолжают работать до истечения срока жизни.
    """
    try:
        await AuthService(dbsession).change_password(
            user,
            current_password=form_data.current_password,
            new_password=form_data.new_password,
        )
    except AuthenticationError:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST, detail="Текущий пароль неверный"
        )
