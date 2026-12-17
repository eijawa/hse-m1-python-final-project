import logging
from collections.abc import Iterator

import httpx
import pytest

from server.core.settings import settings

logger = logging.getLogger("functional")


@pytest.fixture(scope="session")
def client() -> Iterator[httpx.Client]:
    """Клиент к запущенному серверу. Адрес: tests.functional.base_url окружения test.

    Каждый запрос и ответ логирует сам httpx (логгер `httpx`, уровень INFO).
    """
    base_url = settings.tests.functional.base_url
    logger.info("Функциональные тесты идут на %s", base_url)

    with httpx.Client(base_url=base_url, timeout=10) as http_client:
        yield http_client
