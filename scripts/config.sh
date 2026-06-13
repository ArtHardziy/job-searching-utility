#!/usr/bin/env bash
# Общие настройки для всех hh-скриптов. Правь параметры поиска здесь.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Бинарь hh-applicant-tool (pipx ставит сюда). Уточни командой: which hh-applicant-tool
HH_BIN="${HH_BIN:-$HOME/.local/bin/hh-applicant-tool}"
HH_PYTHON="${HH_PYTHON:-$HOME/.local/pipx/venvs/hh-applicant-tool/bin/python}"
HH_CONFIG_DIR="${HH_CONFIG_DIR:-$HOME/Library/Application Support/hh-applicant-tool}"

# Куда писать логи
HH_LOG="${HH_LOG:-$HOME/hh.log}"
HH_EXPORT_DIR="${HH_EXPORT_DIR:-$REPO_DIR/exports}"
HH_UI_HOST="${HH_UI_HOST:-127.0.0.1}"
HH_UI_PORT="${HH_UI_PORT:-8765}"

# Параметры рассылки откликов
HH_SEARCH="${HH_SEARCH:-Java backend}"
# Regex для apply-vacancies. Если задаёшь список через запятую, run_apply.sh
# автоматически преобразует его в regex через `|` для совместимости.
HH_EXCLUDED="${HH_EXCLUDED:-junior|php|python|fullstack|1c|стаж[её]р|\\bqa\\b|\\baqa\\b|\\bsdet\\b|quality assurance|qa automation|manual qa|test engineer|software tester|тестиров|инженер по тестирован}"
HH_FORCE_MESSAGE="${HH_FORCE_MESSAGE:-1}"
HH_USE_AI="${HH_USE_AI:-0}"
HH_LETTER_FILE="${HH_LETTER_FILE:-$REPO_DIR/letters/hh_cover_letter.txt}"

# Параметры автоответов работодателям
HH_REPLY_RESUME_ID="${HH_REPLY_RESUME_ID:-}"
HH_REPLY_ONLY_INVITATIONS="${HH_REPLY_ONLY_INVITATIONS:-1}"
HH_REPLY_PERIOD_DAYS="${HH_REPLY_PERIOD_DAYS:-7}"
HH_REPLY_MAX_PAGES="${HH_REPLY_MAX_PAGES:-25}"
HH_REPLY_USE_AI="${HH_REPLY_USE_AI:-0}"
HH_REPLY_MESSAGE_FILE="${HH_REPLY_MESSAGE_FILE:-$REPO_DIR/letters/hh_reply_message.txt}"
HH_REPLY_SYSTEM_PROMPT="${HH_REPLY_SYSTEM_PROMPT:-Ты — соискатель на HeadHunter. Отвечай вежливо, кратко и по делу. Не обещай ничего, чего нет в резюме.}"
HH_REPLY_MESSAGE_PROMPT="${HH_REPLY_MESSAGE_PROMPT:-Напиши короткий ответ работодателю на основе истории переписки. Если зовут на созвон или интервью, подтверди интерес и предложи обсудить детали.}"

# pipx кладёт бинари в ~/.local/bin — добавим в PATH на случай запуска из launchd
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
