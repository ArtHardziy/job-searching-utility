# Автоматизация запуска hh-applicant-tool (launchd)

Готовый комплект для автоматической рассылки откликов, автоответов работодателям,
сбора статистики и поднятия резюме на hh.ru по расписанию. Механизм — `launchd`
(нативный для macOS, переживает перезагрузки, без проблем cron с Full Disk Access).

## Что внутри

| Файл | Назначение |
| --- | --- |
| `config.sh` | Параметры поиска, автоответов, путей к конфигу hh, логам и экспортам |
| `install_hh.sh` | Установка pipx + hh-applicant-tool + браузер playwright |
| `run_apply.sh` | Обёртка: рассылка откликов с логированием и экспортом статистики |
| `run_reply.sh` | Обёртка: автоответы работодателям с защитой от дублей |
| `run_update.sh` | Обёртка: поднятие даты резюме |
| `export_stats.sh` | Экспортирует snapshot, агрегаты и dashboard в `../exports/` |
| `serve_hh_ui.py` | Локальный HTTP-сервер для UI со статистикой и кнопками запуска |
| `run_ui.sh` | Поднимает локальную UI на `http://127.0.0.1:8765` с запуском задач и просмотром всех артефактов |
| `run_tests.sh` | Запускает безопасный локальный тестовый слой без реальных hh-действий |
| `hh_apply_with_patch.py` | Патч рантайма для откликов на вакансии с вопросами |
| `hh_reply_with_patch.py` | Патч рантайма для безопасных автоответов |
| `com.hh.apply.plist.template` | публичный шаблон launchd-агента: рассылка ежедневно в 9:30 |
| `com.hh.reply.plist.template` | публичный шаблон launchd-агента: автоответы в 11:00 и 17:00 |
| `com.hh.update.plist.template` | публичный шаблон launchd-агента: поднятие резюме каждые 4 часа (0,4,8,12,16,20) |
| `setup_launchd.sh` | Устанавливает и загружает все агенты |
| `uninstall_launchd.sh` | Снимает агенты |

## Установка — 3 шага

Открой Terminal и выполни по порядку.

```bash
REPO_DIR="<repo-path>"
cd "$REPO_DIR/scripts"
chmod +x *.sh

# 1) Установка инструмента (один раз)
./install_hh.sh

# 2) Авторизация в hh — интерактивно, один раз (капча/СМС руками)
hh-applicant-tool -vv authorize '<твой телефон или email>' -p '<пароль>'
hh-applicant-tool whoami      # должно показать твой профиль

# 3) Установка расписания
./setup_launchd.sh
```

Всё. Дальше запуски идут сами: рассылка в 9:30, автоответы в 11:00 и 17:00,
поднятие резюме каждые 4 часа.

## Настройка под себя

Параметры поиска правятся в `config.sh`:

```bash
HH_SEARCH="Kotlin backend"
HH_EXCLUDED="junior|php|python|fullstack|1c|стаж[её]р|\\bqa\\b|\\baqa\\b|\\bsdet\\b|quality assurance|qa automation|manual qa|test engineer|software tester|тестиров|инженер по тестированию"
HH_LETTER_FILE="$REPO_DIR/letters/hh_cover_letter.txt"
HH_REPLY_ONLY_INVITATIONS="1"
HH_REPLY_USE_AI="0"
```

По умолчанию ко всем откликам прикладывается сопроводительное из
`../letters/hh_cover_letter.txt`. Шаблон автоответов работодателям лежит в
`../letters/hh_reply_message.txt`.

Расписание — в `scripts/com.hh.*.plist.template` или в локальных
`scripts/com.hh.*.plist` (ключ `StartCalendarInterval`). Локальные plist не
коммитятся. После правки `./setup_launchd.sh` перезагрузит агенты.

## Управление

```bash
# Запустить прямо сейчас, не дожидаясь расписания
launchctl kickstart -k gui/$(id -u)/com.hh.apply
launchctl kickstart -k gui/$(id -u)/com.hh.reply
launchctl kickstart -k gui/$(id -u)/com.hh.update

# Посмотреть, что загружено
launchctl list | grep hh

# Выгрузить сводку вручную
./export_stats.sh

# Поднять локальную UI
./run_ui.sh
# затем открыть http://127.0.0.1:8765
# внутри UI доступны ручной запуск, логи, история и preview всех файлов из ../exports/

# Безопасные тесты без реальных hh-действий
./run_tests.sh

# Логи
tail -f ~/hh.log            # вывод самого инструмента
tail -f ~/hh.launchd.log    # вывод launchd (ошибки запуска)

# Снять автоматизацию
./uninstall_launchd.sh
```

## Важно

- ⚠️ Автоматические отклики формально нарушают правила hh.ru — риск ограничения
  аккаунта ненулевой. Дневной лимит ~200 откликов. Используешь на свой риск.
- Автоответы по умолчанию отправляются только на приглашения. Это снижает риск
  дублей и странных диалогов. Если включишь AI-режим (`HH_REPLY_USE_AI=1`),
  сначала прогони `run_reply.sh` вручную и посмотри логи.
- Перед первым боевым прогоном прогони dry-run (см. `../hh-automation-setup.md`, п.3),
  чтобы убедиться, что в выдаче только релевантные вакансии.
- launchd запускает задачи только когда Mac включён (спящий — нет; пропущенные
  по расписанию запуски выполнятся при ближайшем пробуждении).
- Токены hh живут 2 недели и обновляются автоматически; если протухли —
  `hh-applicant-tool refresh-token` или повторный `authorize`.
- Актуальное состояние всегда лежит в локальном `../exports/`. Этот каталог не
  коммитится, потому что содержит историю откликов, работодателей и статусы.
- Для живого просмотра и ручного запуска automation wrappers есть локальная UI на
  `http://127.0.0.1:8765`, запускается через `./run_ui.sh`. Там же есть каталог
  всех артефактов из `../exports/` с preview для `csv/json/jsonl/md/html/log`.
- Для анализа в Excel/Sheets есть отдельные файлы:
  `hh_active_negotiations.csv`, `hh_state_counts.csv`, `hh_employer_counts.csv`,
  `hh_resume_counts.csv`, `hh_skipped_by_reason.csv`.
- История каждого запуска складывается в `../exports/history/`:
  `hh_export_runs.csv`, `hh_export_runs.jsonl` и timestamp-based snapshot-файлы.
- Реальные резюме, письма, `exports/`, config, токены, cookies, БД и логи должны
  оставаться только локально. В публичный репозиторий добавляются только
  `.example` и `.template` файлы.
