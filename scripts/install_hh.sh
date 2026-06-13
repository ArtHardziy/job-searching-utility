#!/usr/bin/env bash
# Установка hh-applicant-tool на macOS. Запускать один раз.
set -euo pipefail

echo "==> Проверяю Python (нужен >= 3.11)"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python3 не найден. Поставь: brew install python@3.12" >&2
  exit 1
fi
python3 --version

echo "==> Проверяю Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew не найден. Установи с https://brew.sh, затем перезапусти скрипт." >&2
  exit 1
fi

echo "==> Ставлю pipx"
brew install pipx
pipx ensurepath

echo "==> Ставлю hh-applicant-tool[playwright,pillow]"
pipx install 'hh-applicant-tool[playwright,pillow]' || \
  pipx upgrade 'hh-applicant-tool[playwright,pillow]'

echo "==> Доустанавливаю браузер playwright"
"$HOME/.local/bin/hh-applicant-tool" install

echo
echo "Готово. Бинарь: $(which hh-applicant-tool 2>/dev/null || echo "$HOME/.local/bin/hh-applicant-tool")"
echo
echo "Следующий шаг — авторизация (один раз, интерактивно):"
echo "  hh-applicant-tool -vv authorize '<телефон или email>' -p '<пароль>'"
echo "  hh-applicant-tool whoami   # проверка"
echo
echo "Если вход не проходит (капча) — ручной режим:"
echo "  hh-applicant-tool authorize --manual"
