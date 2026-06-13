#!/usr/bin/env bash
# Локальная UI для статистики и ручного запуска automation wrappers.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

export HH_UI_HOST="${HH_UI_HOST:-127.0.0.1}"
export HH_UI_PORT="${HH_UI_PORT:-8765}"

exec python3 "$DIR/serve_hh_ui.py"
