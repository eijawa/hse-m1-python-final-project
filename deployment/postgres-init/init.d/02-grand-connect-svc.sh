#!/bin/bash
set -e

psql --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" -c "GRANT CONNECT ON DATABASE \"$POSTGRES_DB\" TO elibrary_svc;"
