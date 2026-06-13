#!/usr/bin/env bash
# Выгружает и удаляет launchd-агенты hh.
set -euo pipefail
AGENTS="$HOME/Library/LaunchAgents"
UID_NUM="$(id -u)"
for p in com.hh.apply com.hh.update com.hh.reply; do
  launchctl bootout "gui/$UID_NUM/$p" 2>/dev/null || true
  rm -f "$AGENTS/$p.plist"
  echo "Удалён $p"
done
echo "Готово."
