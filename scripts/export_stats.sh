#!/usr/bin/env bash
# Экспортирует snapshot, агрегаты и dashboard в ./exports.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

mkdir -p "$HH_EXPORT_DIR"
echo "===== $(date '+%Y-%m-%d %H:%M:%S') export-stats =====" >> "$HH_LOG"

"$HH_PYTHON" "$DIR/export_hh_stats.py" \
  --hh-bin "$HH_BIN" \
  --config-dir "$HH_CONFIG_DIR" \
  --export-dir "$HH_EXPORT_DIR" \
  --max-pages "$HH_REPLY_MAX_PAGES"
