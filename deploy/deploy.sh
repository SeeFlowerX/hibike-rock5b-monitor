#!/usr/bin/env bash
# Full one-click build & deployment script for Hibike! ROCK 5B Monitor (Frontend + Backend + Systemd).
set -euo pipefail

ROCK5B_HOST="${1:-${ROCK5B_HOST:-root@10.55.0.2}}"
HIBIKE_PORT="${HIBIKE_PORT:-12496}"
REMOTE_ROOT="${REMOTE_ROOT:-/opt/hibike-monitor}"
REMOTE_DB_DIR="${REMOTE_DB_DIR:-/var/lib/hibike-monitor}"
DISPLAY_HOST="${ROCK5B_HOST#*@}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "[deploy] ERROR: 'node' and 'npm' are required in PATH to build the frontend bundle." >&2
  exit 1
fi

echo "[deploy] Building frontend SPA bundle (node $(node -v), npm $(npm -v))..."
(
  cd "${REPO_ROOT}/frontend"
  if [ ! -d "node_modules" ]; then
    npm ci
  fi
  npm run build
)

echo "[deploy] Checking SSH connectivity to ${ROCK5B_HOST}..."
ssh -o ConnectTimeout=5 "${ROCK5B_HOST}" "uname -sr" >/dev/null
ssh "${ROCK5B_HOST}" "mkdir -p '${REMOTE_ROOT}/backend' '${REMOTE_ROOT}/frontend/dist' '${REMOTE_DB_DIR}'"

echo "[deploy] Syncing frontend/dist -> ${ROCK5B_HOST}:${REMOTE_ROOT}/frontend/dist/..."
rsync -av --delete \
  --exclude='.DS_Store' \
  "${REPO_ROOT}/frontend/dist/" "${ROCK5B_HOST}:${REMOTE_ROOT}/frontend/dist/"

echo "[deploy] Syncing backend + systemd unit via deploy_backend.sh..."
ROCK5B_HOST="${ROCK5B_HOST}" HIBIKE_PORT="${HIBIKE_PORT}" REMOTE_ROOT="${REMOTE_ROOT}" REMOTE_DB_DIR="${REMOTE_DB_DIR}" \
  "${SCRIPT_DIR}/deploy_backend.sh" "${ROCK5B_HOST}"
