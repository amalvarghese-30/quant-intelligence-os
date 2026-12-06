#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "[Quant OS] Backing up SQLite/Parquet data directory..."
tar -czf "$BACKUP_DIR/quant_os_data_${TIMESTAMP}.tar.gz" ./data

echo "[Quant OS] Backup created: $BACKUP_DIR/quant_os_data_${TIMESTAMP}.tar.gz"
