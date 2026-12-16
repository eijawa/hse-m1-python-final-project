from contextlib import suppress
from typing import Annotated

from fastapi import Depends, Form, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import (
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_401_UNAUTHORIZED,
    HTTP_409_CONFLICT,
)

from server.api.auth.v1.router import router
from server.api.auth.v1.schemas.authentication import (
    AuthenticationTokenResponseModel,
    SignOutRequestForm,
    SignUpRequestForm,
)
from server.api.deps import postgres, require
from server.core.exc import AlreadyExistsError, NotExistsError
from server.core.security.permissions import Permissions
from server.models.users import UserModel
from server.services.auth import AuthenticationError, AuthService, InactiveUserError
from server.services.users import UsersService


@router.post(path="/sign-in", response_model=AuthenticationTokenResponseModel)
async def sign_in(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    a2_serv = AuthService(dbsession)

    try:
        access_token, refresh_token = await a2_serv.authenticate_user_by_credentials(
            username=form_data.username, password=form_data.password
        )
    except (InactiveUserError, AuthenticationError, NotExistsError):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Аутентификация завершилась с ошибкой",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticationTokenResponseModel(
        access_token=access_token, refresh_token=refresh_token
    )


@router.post(path="/sign-up", status_code=HTTP_201_CREATED)
async def sign_up(
    form_data: Annotated[SignUpRequestForm, Form()],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    u_serv = UsersService(dbsession)

    try:
        await u_serv.create_user(
            username=form_data.username, password=form_data.password
        )
    except AlreadyExistsError:
        raise HTTPException(
            status_code=HTTP_409_CONFLICT, detail="Пользователь существует"
        )


@router.post(path="/sign-out", status_code=HTTP_204_NO_CONTENT)
async def sign_out(
    form_data: Annotated[SignOutRequestForm, Form()],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    with suppress(Exception):
        await AuthService(dbsession).revoke_refresh_token(form_data.refresh_token)


@router.post(path="/sign-out-all", status_code=HTTP_204_NO_CONTENT)
async def sign_out_all(
    user: Annotated[UserModel, require(Permissions.users_me)],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
) -> None:
    """Завершает все сессии текущего пользователя: отзывает все его refresh-токены.

    Выданные access-токены продолжают работать до истечения срока жизни.
    """
    await AuthService(dbsession).revoke_all_refresh_tokens(user)
