#!/usr/bin/env bash
# Поднятие даты резюме (бесплатный аналог "Продвижения"). По расписанию каждые 4 часа.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

echo "===== $(date '+%Y-%m-%d %H:%M:%S') update-resumes =====" >> "$HH_LOG"
"$HH_BIN" -c "$HH_CONFIG_DIR" update-resumes >> "$HH_LOG" 2>&1
bash "$DIR/export_stats.sh" >> "$HH_LOG" 2>&1
