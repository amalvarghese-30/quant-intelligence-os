#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/node/bin:$PATH"
APP_DIR="$HOME/apps/quant-intelligence-os"
cd "$APP_DIR/backend"

SECRET=$(./venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))")

cat > .env <<EOF
APP_ENV=production
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
HOST=127.0.0.1
PORT=4008
SECRET_KEY=$SECRET
DATABASE_URL=sqlite+aiosqlite:///./data/quant_os.db
DATA_DIR=./data
PARQUET_DIR=./data/parquet
RAW_STORAGE_DIR=./data/raw
OLLAMA_BASE_URL=http://127.0.0.1:11434
OPEN_METEO_NONCOMMERCIAL_OK=true
EOF

pm2 delete quant-os-api 2>/dev/null || true
pm2 delete quant-os-web 2>/dev/null || true

pm2 start "$APP_DIR/backend/run_server.py" \
  --name quant-os-api \
  --interpreter "$APP_DIR/backend/venv/bin/python" \
  --cwd "$APP_DIR/backend"

pm2 start "$APP_DIR/frontend/serve.mjs" \
  --name quant-os-web \
  --interpreter "$HOME/.local/node/bin/node" \
  --cwd "$APP_DIR/frontend"

pm2 save
sleep 3

echo "=== Health Direct (4008) ==="
curl -sS http://127.0.0.1:4008/api/health
echo ""
echo "=== Health via Frontend Proxy (3008) ==="
curl -sS http://127.0.0.1:3008/api/health
echo ""
echo "=== Running VPS Pytest ==="
cd "$APP_DIR"
./backend/venv/bin/python -m pytest tests/ -v
pm2 list
