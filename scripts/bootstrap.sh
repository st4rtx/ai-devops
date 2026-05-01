#!/usr/bin/env bash
# Spin up everything for local development.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "▶ Starting infra (postgres, redis, minio)..."
docker compose -f "$ROOT/infra/docker/docker-compose.yml" up -d postgres redis minio

echo "▶ Installing API deps..."
cd "$ROOT/apps/api"
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

echo "▶ Running migrations..."
alembic upgrade head

echo "✅ Done. Run:"
echo "  cd apps/api && uvicorn app.main:app --reload"
echo "  cd apps/web && npm install && npm run dev"
