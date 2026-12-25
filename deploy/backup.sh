#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
exec docker compose exec -T app python -m app.manage backup
