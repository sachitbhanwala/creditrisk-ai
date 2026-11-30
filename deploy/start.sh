#!/bin/sh
set -eu

: "${APP_PASSWORD:?Set APP_PASSWORD to protect the hosted workspace}"
: "${DATABASE_URL:?Set DATABASE_URL to a PostgreSQL connection string}"
alembic upgrade head
exec uvicorn backend.app.hosted:create_hosted_app --factory --host 0.0.0.0 --port "${PORT:-8080}" --limit-concurrency 12 --no-access-log
