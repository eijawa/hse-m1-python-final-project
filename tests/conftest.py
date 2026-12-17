import logging
import os

# Окружение выставляется до первого импорта `server`: настройки и движок БД
# создаются при импорте модулей. Значение задаётся принудительно, чтобы тесты
# не ушли в базу другого окружения
os.environ["SERVER_RUNARGS__ENVIRONMENT"] = "test"

import pytest  # noqa: E402

_CATEGORIES = ("unit", "integration", "functional")


def pytest_configure(config: pytest.Config) -> None:
    """Включает живой вывод логов, когда запрошены функциональные тесты.

    Шаги сценариев и HTTP-запросы (логгер httpx) печатаются по ходу выполнения.
    Явно переданный --log-cli-level не перекрывается.
    """
    markexpr = (config.option.markexpr or "").strip()
    wants_functional = "functional" in markexpr and not markexpr.startswith("not")

    if wants_functional and config.option.log_cli_level is None:
        config.option.log_cli_level = "INFO"
        config.option.log_cli_format = "%(asctime)s %(levelname)-5s [%(name)s] %(message)s"
        config.option.log_cli_date_format = "%H:%M:%S"
        # alembic логирует подключение плагинов при импорте интеграционного conftest
        logging.getLogger("alembic").setLevel(logging.WARNING)


# tryfirst: метки должны появиться до отбора тестов по `-m`
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Помечает тест категорией по имени каталога: tests/<категория>/..."""
    for item in items:
        for category in _CATEGORIES:
            if category in item.path.parts:
                item.add_marker(category)
                break
