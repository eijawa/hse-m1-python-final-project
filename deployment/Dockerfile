# syntax=docker/dockerfile:1
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /uvx /bin/

ENV UV_PYTHON_DOWNLOADS=0 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/usr/local \
    PYTHONUNBUFFERED=1

RUN adduser --disabled-password --gecos "" service

WORKDIR /home/service

# Зависимости отдельным слоем: он пересобирается только при смене uv.lock.
# Проект виртуальный (uv.lock: source = { virtual = "." }), поэтому сам он не ставится.
# gcc нужен только на сборку: gunicorn-h1c из gunicorn[fast] не публикует колёса под Linux.
# Ставится и удаляется в одном слое, чтобы не раздувать образ
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    apt-get update -q \
    && apt-get install -yq --no-install-recommends gcc libc6-dev \
    && uv sync --frozen --no-dev --no-install-project \
    && apt-get purge -yq --auto-remove gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

COPY alembic.ini ./
COPY migrations migrations
COPY server server
# Раскладка настроек та же, что в репозитории: server/core/settings.py ищет deployment/
COPY deployment/common.yaml deployment/entrypoint.sh deployment/
COPY deployment/development deployment/development

ENV SERVER_RUNARGS__ENVIRONMENT=development

USER service

EXPOSE 8080

ENTRYPOINT ["sh", "deployment/entrypoint.sh"]
