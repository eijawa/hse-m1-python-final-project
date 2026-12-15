from typing import Annotated

from fastapi import Depends, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import (
    HTTP_401_UNAUTHORIZED,
)

from server.api.auth.v1.router import router
from server.api.auth.v1.schemas.authentication import (
    AuthenticationTokenResponseModel,
    RefreshTokenRequestForm,
)
from server.api.deps import postgres
from server.core.exc import NotExistsError
from server.services.auth import AuthenticationError, AuthService, InactiveUserError


@router.post(path="/token/refresh", response_model=AuthenticationTokenResponseModel)
async def refresh_access_token(
    form_data: Annotated[RefreshTokenRequestForm, Form()],
    dbsession: Annotated[AsyncSession, Depends(postgres)],
):
    try:
        access_token, refresh_token = await AuthService(dbsession).refresh_access_token(
            form_data.refresh_token
        )
        return AuthenticationTokenResponseModel(
            access_token=access_token, refresh_token=refresh_token
        )
    except (InactiveUserError, AuthenticationError, NotExistsError):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Аутентификация завершилась с ошибкой",
            headers={"WWW-Authenticate": "Bearer"},
        )
