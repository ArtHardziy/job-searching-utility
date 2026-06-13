#!/usr/bin/env bash
# Рассылка откликов. Запускается по расписанию (launchd) и вручную.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

echo "===== $(date '+%Y-%m-%d %H:%M:%S') apply-vacancies =====" >> "$HH_LOG"

normalize_excluded_filter() {
  local raw="${1:-}"
  local item
  local -a items=()
  local -a filtered=()

  [[ -z "$raw" ]] && return 0

  if [[ "$raw" == *"|"* ]]; then
    printf '%s' "$raw"
    return 0
  fi

  IFS=',' read -r -a items <<< "$raw"
  for item in "${items[@]}"; do
    item="${item#"${item%%[![:space:]]*}"}"
    item="${item%"${item##*[![:space:]]}"}"
    [[ -n "$item" ]] && filtered+=("$item")
  done

  local IFS='|'
  printf '%s' "${filtered[*]}"
}

HH_EXCLUDED_REGEX="$(normalize_excluded_filter "$HH_EXCLUDED")"

APPLY_ARGS=(
  -c "$HH_CONFIG_DIR"
  -vv
  apply-vacancies
  --search "$HH_SEARCH"
  --excluded-filter "$HH_EXCLUDED_REGEX"
)

if [[ "$HH_FORCE_MESSAGE" == "1" ]]; then
  APPLY_ARGS+=(--force-message)
fi

if [[ "$HH_USE_AI" == "1" ]]; then
  APPLY_ARGS+=(--use-ai)
fi

if [[ -f "$HH_LETTER_FILE" ]]; then
  APPLY_ARGS+=(--letter-file "$HH_LETTER_FILE")
fi

"$HH_PYTHON" "$DIR/hh_apply_with_patch.py" "${APPLY_ARGS[@]}" >> "$HH_LOG" 2>&1
bash "$DIR/export_stats.sh" >> "$HH_LOG" 2>&1
