#!/usr/bin/env bash
# Экспортирует snapshot, агрегаты и dashboard в ./exports.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

mkdir -p "$HH_EXPORT_DIR"

log_header="===== $(date '+%Y-%m-%d %H:%M:%S') export-stats ====="
if { : >> "$HH_LOG"; } 2>/dev/null; then
  echo "$log_header" >> "$HH_LOG"
else
  echo "$log_header"
  echo "Warning: cannot write HH_LOG=$HH_LOG; continuing with task log only"
fi

"$HH_PYTHON" "$DIR/export_hh_stats.py" \
  --hh-bin "$HH_BIN" \
  --config-dir "$HH_CONFIG_DIR" \
  --export-dir "$HH_EXPORT_DIR" \
  --max-pages "$HH_REPLY_MAX_PAGES"
