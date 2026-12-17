import asyncio
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from sqlalchemy import pool, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import server.models  # noqa: F401  # регистрирует все модели в метаданных
from server.api.deps import postgres
from server.app import factory
from server.core.db import CONNECTION_STRING, SQLAORMBase, engine
from server.core.security.default_roles import DEFAULT_USER_ROLE_NAME
from server.core.security.passwords import hash_password
from server.core.settings import settings
from server.models.users import UserModel
from server.repositories.roles import RolesRepository
from server.services.collections import default_collection
from tests.integration.helpers import DEFAULT_PASSWORD, CreateUser, SignIn

PROJECT_ROOT = Path(__file__).parents[2]


def _ensure_test_database() -> None:
    """Защита от запуска против не тестовой базы: перед прогоном схема удаляется."""
    database = settings.databases.postgres.default.default_database
    if not str(database).endswith("_test"):
        pytest.exit(
            f"Интеграционные тесты запускаются только на базе *_test, получена {database!r}",
            returncode=1,
        )


async def _drop_schema() -> None:
    drop_engine = create_async_engine(CONNECTION_STRING, poolclass=pool.NullPool)
    async with drop_engine.begin() as connection:
        await connection.run_sync(SQLAORMBase.metadata.drop_all)
        await connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await drop_engine.dispose()


@pytest.fixture(scope="session")
async def migrated_database() -> None:
    """Каждый прогон начинается с чистой схемы, собранной миграциями."""
    _ensure_test_database()
    await _drop_schema()

    # env.py миграций сам вызывает asyncio.run, поэтому alembic запускается в отдельном потоке
    alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
    await asyncio.to_thread(command.upgrade, alembic_config, "head")


@pytest.fixture(scope="session")
async def app(migrated_database: None) -> AsyncIterator[FastAPI]:
    application = factory()
    # lifespan синхронизирует права и роли по умолчанию
    async with LifespanManager(application):
        yield application


@pytest.fixture
async def db_session(app: FastAPI) -> AsyncIterator[AsyncSession]:
    """Сессия внутри внешней транзакции, которая откатывается после теста.

    Приложение получает эту же сессию через подмену зависимости `postgres`.
    """
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )

        async def _override_postgres() -> AsyncIterator[AsyncSession]:
            yield session

        app.dependency_overrides[postgres] = _override_postgres
        try:
            yield session
        finally:
            app.dependency_overrides.pop(postgres, None)
            await session.close()
            await transaction.rollback()


@pytest.fixture
async def client(app: FastAPI, db_session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def create_user(db_session: AsyncSession) -> CreateUser:
    async def _create_user(
        username: str,
        password: str = DEFAULT_PASSWORD,
        *,
        roles: Sequence[str] = (DEFAULT_USER_ROLE_NAME,),
        is_active: bool = True,
    ) -> UserModel:
        roles_repository = RolesRepository(db_session)
        user = UserModel(
            username=username,
            password_hash=hash_password(password),
            is_active=is_active,
            roles=[await roles_repository.get(name=name) for name in roles],
            # Как UsersService.create_user: «Избранное» есть у каждого пользователя
            collections=[default_collection()],
        )
        db_session.add(user)
        await db_session.flush()
        return user

    return _create_user


@pytest.fixture
def sign_in(client: httpx.AsyncClient) -> SignIn:
    async def _sign_in(username: str, password: str = DEFAULT_PASSWORD) -> httpx.Response:
        return await client.post(
            "/auth/v1/sign-in", data={"username": username, "password": password}
        )

    return _sign_in
