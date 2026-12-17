from collections.abc import Collection, Sequence

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError, NotExistsError, SelfModificationError
from server.core.lib.contrib.datetime import nowutc
from server.core.security.default_roles import DEFAULT_USER_ROLE_NAME
from server.core.security.passwords import hash_password
from server.models.users import UserModel
from server.repositories.roles import RolesRepository
from server.repositories.tokens import TokensRepository
from server.repositories.users import UsersRepository
from server.services.collections import default_collection

logger = structlog.get_logger(__name__)


class UnknownRolesError(ValueError):
    def __init__(self, names: Collection[str]) -> None:
        self.names = sorted(names)
        super().__init__(f"Роли не существуют: {', '.join(self.names)}")


class UsersService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

        self._users = UsersRepository(session)
        self._roles = RolesRepository(session)
        self._tokens = TokensRepository(session)

    async def create_user(
        self, username: str, password: str, role_name: str = DEFAULT_USER_ROLE_NAME
    ) -> UserModel:
        _exists = await self._users.exists(username=username)

        if _exists:
            err = f"<User> с {username=} уже существует"
            raise AlreadyExistsError(err)

        roles = []
        role = await self._roles.get(name=role_name)

        if not role:
            msg = f"Переданная <Role> с {role_name=} не найдена. Пользователь останется без роли"
            logger.warning(msg)
        else:
            roles.append(role)

        hashed_password = hash_password(password)

        obj = UserModel(
            username=username,
            password_hash=hashed_password,
            roles=roles,
            collections=[default_collection()],
        )
        self._users.create(obj)

        await self._session.flush()
        return obj

    async def list_users(
        self, *, limit: int, offset: int
    ) -> tuple[Sequence[UserModel], int]:
        items = await self._users.list_with_roles(limit=limit, offset=offset)
        total = await self._users.count()

        return items, total

    async def get_user(self, username: str) -> UserModel:
        obj = await self._users.get_with_roles(username=username)

        if obj is None:
            err = f"<User> с {username=} не существует"
            raise NotExistsError(err)

        return obj

    async def set_active(
        self, username: str, *, is_active: bool, actor: UserModel
    ) -> None:
        obj = await self.get_user(username)

        if obj.user_id == actor.user_id:
            err = "Нельзя менять активность собственной учётной записи"
            raise SelfModificationError(err)

        if obj.is_active == is_active:
            return

        obj.is_active = is_active
        obj.modified_at = nowutc()

        # Access-токены отсекает get_current_user по is_active,
        # refresh-токены отзываем сразу, чтобы не оставлять живых сессий
        if not is_active:
            await self._tokens.revoke_all(user_id=obj.user_id)

        await self._session.flush()

    async def set_roles(
        self, username: str, role_names: Collection[str], *, actor: UserModel
    ) -> UserModel:
        obj = await self.get_user(username)

        if obj.user_id == actor.user_id:
            err = "Нельзя менять роли собственной учётной записи"
            raise SelfModificationError(err)

        role_names = set(role_names)
        roles = await (await self._roles.stream(name=role_names)).all()

        unknown = role_names - {r.name for r in roles}
        if unknown:
            raise UnknownRolesError(unknown)

        obj.roles = list(roles)
        obj.modified_at = nowutc()

        await self._session.flush()

        # Повторный запрос догружает права новых ролей (у RoleModel.permissions lazy="raise")
        return await self.get_user(username)
