#!/usr/bin/env bash
# Safe, idempotent backend-only deployment script for Hibike! ROCK 5B Monitor.
# Preserves /opt/hibike-monitor/frontend/dist and only restarts hibike-monitor.service.
set -euo pipefail

ROCK5B_HOST="${1:-${ROCK5B_HOST:-root@10.55.0.2}}"
HIBIKE_PORT="${HIBIKE_PORT:-12496}"
REMOTE_ROOT="${REMOTE_ROOT:-/opt/hibike-monitor}"
REMOTE_DB_DIR="${REMOTE_DB_DIR:-/var/lib/hibike-monitor}"
DISPLAY_HOST="${ROCK5B_HOST#*@}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[deploy] Checking SSH connectivity to ${ROCK5B_HOST}..."
ssh -o ConnectTimeout=5 "${ROCK5B_HOST}" "uname -sr" >/dev/null

echo "[deploy] Preparing directories on ${ROCK5B_HOST} (preserving frontend/dist)..."
ssh "${ROCK5B_HOST}" "mkdir -p '${REMOTE_ROOT}/backend' '${REMOTE_ROOT}/frontend/dist' '${REMOTE_DB_DIR}'"

echo "[deploy] Syncing backend/*.py -> ${ROCK5B_HOST}:${REMOTE_ROOT}/backend/..."
rsync -av --delete \
  --exclude='__pycache__/' \
  --exclude='*.pyc' \
  --exclude='.DS_Store' \
  "${REPO_ROOT}/backend/" "${ROCK5B_HOST}:${REMOTE_ROOT}/backend/"

echo "[deploy] Installing systemd unit /etc/systemd/system/hibike-monitor.service..."
scp -q "${REPO_ROOT}/deploy/hibike-monitor.service" "${ROCK5B_HOST}:/etc/systemd/system/hibike-monitor.service"

echo "[deploy] Enabling and restarting hibike-monitor.service..."
ssh "${ROCK5B_HOST}" "systemctl daemon-reload && systemctl enable hibike-monitor.service >/dev/null && systemctl restart hibike-monitor.service"

echo "[deploy] Waiting for http://${DISPLAY_HOST}:${HIBIKE_PORT}/healthz..."
for _ in $(seq 1 25); do
  if ssh "${ROCK5B_HOST}" "curl -fsS http://127.0.0.1:${HIBIKE_PORT}/healthz" >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

HEALTH_JSON="$(ssh "${ROCK5B_HOST}" "curl -fsS http://127.0.0.1:${HIBIKE_PORT}/healthz")"
echo "[deploy] /healthz -> ${HEALTH_JSON}"
ssh "${ROCK5B_HOST}" "systemctl is-active hibike-monitor.service" >/dev/null
echo "[deploy] SUCCESS: hibike-monitor.service is live on http://${DISPLAY_HOST}:${HIBIKE_PORT}"
