#!/usr/bin/env bash
# Автоответы работодателям. Запускается по расписанию (launchd) и вручную.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=config.sh
source "$DIR/config.sh"

echo "===== $(date '+%Y-%m-%d %H:%M:%S') reply-employers =====" >> "$HH_LOG"

REPLY_ARGS=(
  -c "$HH_CONFIG_DIR"
  -vv
  reply-employers
)

if [[ -n "$HH_REPLY_RESUME_ID" ]]; then
  REPLY_ARGS+=(--resume-id "$HH_REPLY_RESUME_ID")
fi

REPLY_ARGS+=(
  --period "$HH_REPLY_PERIOD_DAYS"
  --max-pages "$HH_REPLY_MAX_PAGES"
)

if [[ "$HH_REPLY_ONLY_INVITATIONS" == "1" ]]; then
  REPLY_ARGS+=(--only-invitations)
fi

if [[ "$HH_REPLY_USE_AI" == "1" ]]; then
  REPLY_ARGS+=(
    --use-ai
    --system-prompt "$HH_REPLY_SYSTEM_PROMPT"
    --message-prompt "$HH_REPLY_MESSAGE_PROMPT"
  )
else
  if [[ -f "$HH_REPLY_MESSAGE_FILE" ]]; then
    REPLY_TEMPLATE="$(<"$HH_REPLY_MESSAGE_FILE")"
    REPLY_ARGS+=(--reply-message "$REPLY_TEMPLATE")
  else
    echo "Не найден шаблон автоответа: $HH_REPLY_MESSAGE_FILE" >> "$HH_LOG"
    exit 1
  fi
fi

"$HH_PYTHON" "$DIR/hh_reply_with_patch.py" "${REPLY_ARGS[@]}" >> "$HH_LOG" 2>&1
bash "$DIR/export_stats.sh" >> "$HH_LOG" 2>&1
