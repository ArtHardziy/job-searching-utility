#!/usr/bin/env bash
# Устанавливает и загружает launchd-агенты hh. Запускать после install + authorize.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$DIR/.." && pwd)"
AGENTS="$HOME/Library/LaunchAgents"
PLISTS=(com.hh.apply com.hh.update)
PLISTS+=(com.hh.reply)
HH_LAUNCHD_LOG="${HH_LAUNCHD_LOG:-$HOME/hh.launchd.log}"

render_plist() {
  local name="$1"
  local local_plist="$DIR/$name.plist"
  local template_plist="$DIR/$name.plist.template"
  local rendered_plist="$AGENTS/$name.plist"

  if [[ -f "$local_plist" ]]; then
    cp "$local_plist" "$rendered_plist"
    return 0
  fi

  if [[ ! -f "$template_plist" ]]; then
    echo "Не найден ни $local_plist, ни $template_plist" >&2
    return 1
  fi

  sed \
    -e "s|<repo-path>|$REPO_DIR|g" \
    -e "s|<home-dir>|$HOME|g" \
    -e "s|<hh-log-path>|$HH_LAUNCHD_LOG|g" \
    "$template_plist" > "$rendered_plist"
}

echo "==> Делаю скрипты исполняемыми"
chmod +x "$DIR"/*.sh

echo "==> Проверяю авторизацию hh"
if ! "$HOME/.local/bin/hh-applicant-tool" whoami >/dev/null 2>&1; then
  echo "ВНИМАНИЕ: hh-applicant-tool whoami не отвечает — сначала пройди авторизацию:" >&2
  echo "  hh-applicant-tool -vv authorize '<телефон/email>' -p '<пароль>'" >&2
  echo "Продолжаю установку агентов, но без авторизации запуски будут падать." >&2
fi

mkdir -p "$AGENTS"
UID_NUM="$(id -u)"

for p in "${PLISTS[@]}"; do
  echo "==> Устанавливаю $p"
  render_plist "$p"
  # выгружаем, если уже загружен (без ошибки если нет)
  launchctl bootout "gui/$UID_NUM/$p" 2>/dev/null || true
  launchctl bootstrap "gui/$UID_NUM" "$AGENTS/$p.plist"
  launchctl enable "gui/$UID_NUM/$p"
done

echo
echo "Готово. Активные агенты:"
launchctl list | grep -i hh || true
echo
echo "Логи запусков:  ~/hh.log  и  ~/hh.launchd.log"
echo "Проверить вручную сейчас:  launchctl kickstart -k gui/$UID_NUM/com.hh.update"
echo "Снести агенты:  $DIR/uninstall_launchd.sh"
