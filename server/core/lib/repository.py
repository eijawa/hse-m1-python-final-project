from collections.abc import AsyncIterator, Collection
from functools import cached_property
from typing import Generic, TypeVar

from sqlalchemy import Column, Select, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, AsyncScalarResult
from sqlalchemy.orm import DeclarativeBase

M = TypeVar("M", bound=DeclarativeBase)


class Repository(Generic[M]):
    def __init__(self, session: AsyncSession, *, model: type[M]) -> None:
        self._session = session
        self._model = model

    @cached_property
    def _columns(self) -> dict[str, Column]:
        return inspect(self._model).columns

    def _build_search_q(self, **kwargs) -> Select:
        q = select(self._model)

        for k, v in kwargs.items():
            attr_ = getattr(self._model, k)

            # Первая проверка, тк str - Collection
            if isinstance(v, str):
                q = q.where(attr_ == v)
                continue

            if isinstance(v, Collection):
                q = q.where(attr_.in_(v))
            else:
                q = q.where(attr_ == v)

        return q

    async def get(self, **kwargs) -> M | None:
        q = self._build_search_q(**kwargs)

        return await self._session.scalar(q)

    async def exists(self, **kwargs) -> bool:
        obj = await self.get(**kwargs)

        return obj is not None

    async def stream(self, **kwargs) -> AsyncScalarResult[M]:
        q = self._build_search_q(**kwargs)

        return await self._session.stream_scalars(q)

    # Некоторые методы буду являться просто обертками над методами SQLAlchemy,
    # но это цена за соблюдение семантики
    def create(self, obj: M) -> None:
        self._session.add(obj)
