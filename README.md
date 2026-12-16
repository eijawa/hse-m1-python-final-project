# Электронная библиотека

Финальный проект по курсу «Язык Python для разработчиков», магистратура ВШЭ, 1 курс.

## Как запустить

Проект запускается через `docker compose` из каталога `deployment`.

Перед первым запуском создайте файлы настроек из примеров и заполните их:

```sh
cd deployment
cp postgres-init/.postgres.env.example postgres-init/.postgres.env
cp .server.env.example .server.env
```

В `.server.env` укажите секрет для подписи токенов длиной не меньше 32 символов. Сгенерировать его можно так:

```sh
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Как запустить тесты

Нужен [uv](https://docs.astral.sh/uv/). Тесты запускаются из корня репозитория при запущенном проекте.

Модульные и интеграционные тесты:

```sh
uv run pytest
```

Функциональные тесты:

```sh
uv run pytest -m functional
```
