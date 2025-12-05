#!/bin/sh
set -e

# Entry point checks required env vars and starts the app with passed command
print_env() {
  echo "--- Environment (selected) ---"
  echo "QDRANT_URL=${QDRANT_URL:-<not set>}"
  echo "QDRANT_API_KEY=${QDRANT_API_KEY:+<set>}"
  echo "QDRANT_COLLECTION=${QDRANT_COLLECTION:-<not set>}"
  echo "POSTGRES_HOST=${POSTGRES_HOST:-<not set>}"
  echo "POSTGRES_DB=${POSTGRES_DB:-<not set>}"
  echo "POSTGRES_USER=${POSTGRES_USER:-<not set>}"
  echo "POSTGRES_PORT=${POSTGRES_PORT:-<not set>}"
  echo "------------------------------"
}

print_env

# Minimal sanity checks — warn, but do not block (external services may be outside container)
if [ -z "$QDRANT_URL" ]; then
  echo "[WARN] QDRANT_URL is not set. The app will fail to connect to Qdrant if required."
fi
if [ -z "$POSTGRES_HOST" ]; then
  echo "[WARN] POSTGRES_HOST is not set. The app will fail to connect to Postgres if required."
fi

# Execute the container CMD
exec "$@"
