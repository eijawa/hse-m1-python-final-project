import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.exc import AlreadyExistsError
from server.core.security.default_roles import DEFAULT_USER_ROLE_NAME
from server.core.security.passwords import hash_password
from server.models.users import UserModel
from server.repositories.roles import RolesRepository
from server.repositories.users import UsersRepository

logger = structlog.get_logger(__name__)


class UsersService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

        self._users = UsersRepository(session)
        self._roles = RolesRepository(session)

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

        obj = UserModel(username=username, password_hash=hashed_password, roles=roles)
        self._users.create(obj)

        await self._session.flush()
        return obj
