from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from server.api import auth, books, collections, users
from server.core.db import Session, engine
from server.preinit import sync_default_roles, sync_permissions


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    async with Session() as session, session.begin():
        await sync_permissions(session=session)

        await sync_default_roles(session=session)

    yield

    if engine:
        await engine.dispose()


def factory() -> FastAPI:
    app = FastAPI(
        title="Электронная библиотека",
        description="HSE. Магистратура - 1 курс. Финальный проект по Язык Python для разработчиков. Проект - Электронная библиотека",
        root_path="/api",
        redoc_url=None,
        lifespan=lifespan,
    )

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(books.router)
    app.include_router(collections.router)

    return app
