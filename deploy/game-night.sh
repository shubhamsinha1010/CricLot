#!/usr/bin/env bash
# Start CricLot for a friend-group auction (host machine).
# Usage (from repo root):
#   chmod +x deploy/game-night.sh
#   ./deploy/game-night.sh
#
# Then either:
#   A) Same Wi‑Fi → share http://YOUR_LAN_IP:8080
#   B) Remote friends → cloudflared tunnel --url http://localhost:8080

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing dependency: $1"
    exit 1
  }
}

need python3
need npm
need caddy

free_port() {
  local port="$1"
  local pids
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "$pids" ]]; then
    echo "Freeing port $port (pids: $pids)"
    # shellcheck disable=SC2086
    kill $pids 2>/dev/null || true
    sleep 1
    pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "$pids" ]]; then
      # shellcheck disable=SC2086
      kill -9 $pids 2>/dev/null || true
    fi
  fi
}

echo "==> Freeing ports 3000 / 8000 / 8080 (old Next/API break the tunnel)"
free_port 3000
free_port 8000
free_port 8080

cleanup() {
  echo ""
  echo "Stopping…"
  [[ -n "${BACKEND_PID:-}" ]] && kill "$BACKEND_PID" 2>/dev/null || true
  [[ -n "${FRONTEND_PID:-}" ]] && kill "$FRONTEND_PID" 2>/dev/null || true
  [[ -n "${CADDY_PID:-}" ]] && kill "$CADDY_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "==> Backend (FastAPI :8000)"
(
  cd "$ROOT/backend"
  if [[ ! -d .venv ]]; then
    python3 -m venv .venv
    .venv/bin/pip install -e .
  fi
  # shellcheck disable=SC1091
  source .venv/bin/activate
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000
) &
BACKEND_PID=$!

echo "==> Frontend (Next.js :3000, same-origin API via Caddy)"
(
  cd "$ROOT/frontend"
  if [[ ! -d node_modules ]]; then
    npm install
  fi
  export NEXT_PUBLIC_API_BASE_URL=same-origin
  export NEXT_PUBLIC_WS_BASE_URL=same-origin
  # Dev is fine for 10 friends; use build+start if you prefer
  exec npm run dev
) &
FRONTEND_PID=$!

echo "==> Waiting for backend health…"
for _ in $(seq 1 40); do
  if curl -sf http://127.0.0.1:8000/health >/dev/null; then
    break
  fi
  sleep 0.5
done

echo "==> Caddy reverse proxy (:8080)"
caddy run --config "$ROOT/deploy/Caddyfile" &
CADDY_PID=$!

LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || echo "YOUR_LAN_IP")"

echo ""
echo "=============================================="
echo "  CricLot is up"
echo "=============================================="
echo "  On this machine:  http://127.0.0.1:8080"
echo "  Same Wi‑Fi:       http://${LAN_IP}:8080"
echo ""
echo "  Friends elsewhere — in another terminal:"
echo "    brew install cloudflared   # once"
echo "    cloudflared tunnel --url http://localhost:8080"
echo "  Share the https://….trycloudflare.com URL it prints."
echo "  Keep this laptop awake until the auction ends."
echo "=============================================="
echo ""
echo "Ctrl+C to stop everything."

wait
