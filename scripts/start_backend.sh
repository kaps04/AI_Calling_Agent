#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/.."

source .venv/bin/activate

if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

exec python -m uvicorn main:app \
    --host "${API_HOST:-127.0.0.1}" \
    --port "${API_PORT:-8000}"
