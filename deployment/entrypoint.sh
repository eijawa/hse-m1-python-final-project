#!/bin/sh
set -e

alembic upgrade head

# exec: gunicorn заменяет shell и сам получает SIGTERM при остановке контейнера
exec gunicorn "server.app:factory()" -c "deployment/${SERVER_RUNARGS__ENVIRONMENT}/gunicorn.conf.py"
