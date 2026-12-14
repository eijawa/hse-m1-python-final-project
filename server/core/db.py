from sqlalchemy import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from server.core.settings import settings

_settings = settings.databases.postgres.default

CONNECTION_STRING = URL.create(
    drivername=_settings.driver,
    username=_settings.username,
    password=_settings.password,
    host=_settings.host,
    port=_settings.port,
    database=_settings.default_database,
)

engine = create_async_engine(CONNECTION_STRING, echo=False)
Session = async_sessionmaker(engine, expire_on_commit=False)


class SQLAORMBase(DeclarativeBase):
    pass
