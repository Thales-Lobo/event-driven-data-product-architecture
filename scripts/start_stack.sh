#!/usr/bin/env bash
# Build (if needed) and start every container, then block until the stack is ready to be
# exercised. This is the single entrypoint the VS Code "Start Full Stack" task calls (see
# .vscode/tasks.json).
#
# `--wait` returns once every container is running and every declared healthcheck passes:
# the readiness probe is declared once, in docker-compose.yml, and this script blocks on its
# result instead of looping on an endpoint (CONTRIBUTING.md, "Waiting").
set -euo pipefail

# Always run from the repository root, regardless of the caller's cwd.
cd "$(dirname "$0")/.."

echo "🐳 Building and starting the stack; returns once it is healthy..."
docker compose up --build --detach --wait --wait-timeout 180
echo "✅ Stack is ready."
