import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from server.core.security.default_roles import DEFAULT_ROLES
from server.core.security.permissions import Permissions
from server.services.permissions import PermissionsService
from server.services.roles import RolesService

logger = structlog.get_logger(__name__)


async def sync_permissions(session: AsyncSession) -> None:
    p_repo = PermissionsService(session)

    _debug_cnt = 0

    for permission in Permissions:
        try:
            await p_repo.create_permission(
                code=permission.value.key, description=permission.value.description
            )

            _debug_cnt += 1
        except ValueError:
            pass

    logger.info(
        "Права доступа синхронизированы с БД",
        permissions_cnt=len(Permissions),
        synced_cnt=_debug_cnt,
        errors_cnt=len(Permissions) - _debug_cnt,
    )


async def sync_default_roles(session: AsyncSession) -> None:
    r_serv = RolesService(session)

    _debug_cnt = 0

    for default_role in DEFAULT_ROLES:
        permissions_codes = [p.value.key for p in default_role.permissions]

        try:
            await r_serv.create_role(
                name=default_role.name,
                description=default_role.description,
                permissions_codes=[],
            )

            _debug_cnt += 1
        except ValueError:
            pass

        # Отдельно выделяем права,
        # чтобы реализовать таким образом "дополнение прав",
        # если роли по-умолчанию изменятся, но уже будут записаны в БД
        try:
            await r_serv.grant(
                name=default_role.name, permissions_codes=permissions_codes
            )
        except ValueError:
            pass

    logger.info(
        "Роли по-умолчанию синхронизированы с БД",
        roles_cnt=len(DEFAULT_ROLES),
        synced_cnt=_debug_cnt,
        errors_cnt=len(DEFAULT_ROLES) - _debug_cnt,
    )
