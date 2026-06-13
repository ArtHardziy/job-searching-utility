# Runbook для ИИ-агента: автоматизация hh-applicant-tool

Назначение: настроить и поддерживать автоматический запуск `hh-applicant-tool`
на macOS пользователя (рассылка откликов + поднятие резюме) через `launchd`.
Документ предназначен для автономного агента, а не для человека.

## Контекст

- ОС: macOS. Механизм планирования: `launchd` (НЕ cron).
- Артефакты лежат в `$REPO_DIR/scripts/`:
  `config.sh`, `install_hh.sh`, `run_apply.sh`, `run_update.sh`,
  `com.hh.*.plist.template`, `setup_launchd.sh`, `uninstall_launchd.sh`.
- Бинарь после установки: `$HOME/.local/bin/hh-applicant-tool`.
- Логи: `~/hh.log` (вывод инструмента), `~/hh.launchd.log` (вывод launchd).
- Расписание: `com.hh.apply` — ежедневно 9:30; `com.hh.update` — в 0/4/8/12/16/20 ч.

## Жёсткие правила

1. НЕ выполнять шаг авторизации (`authorize`) за пользователя: он интерактивный
   (капча/СМС) и требует логин/пароль. На этом шаге ОСТАНОВИСЬ и передай управление
   человеку с точной командой. Не запрашивай и не сохраняй пароль.
2. НЕ запускай боевую рассылку (`apply-vacancies` без `--dry-run`) до тех пор, пока
   dry-run не подтверждён как релевантный. Авторассылка нарушает правила hh.ru —
   действие с риском для аккаунта; инициирует его человек.
3. Все шаги идемпотентны: перед установкой проверяй текущее состояние, не плоди дубли.
4. Команды на машине пользователя выполняются в его shell (Terminal/исполнение
   команд), НЕ в песочнице агента — пути должны существовать на машине пользователя.

## Процедура

### Шаг 0. Предпроверки
```bash
sw_vers -productVersion              # ожидается macOS
python3 --version                    # требуется >= 3.11
command -v brew || echo "NO_BREW"    # нужен Homebrew
ls "$REPO_DIR/scripts"
```
Если `NO_BREW` или Python < 3.11 → СТОП, сообщи пользователю предусловия, не продолжай.

### Шаг 1. Установка инструмента (идемпотентно)
```bash
command -v hh-applicant-tool && echo "ALREADY_INSTALLED" || \
  bash "$REPO_DIR/scripts/install_hh.sh"
```
Критерий успеха: `hh-applicant-tool -h` завершается с кодом 0.

### Шаг 2. Авторизация — ТОЧКА ОСТАНОВА (делает человек)
```bash
hh-applicant-tool whoami            # проверка: уже авторизован?
```
- Если выводит профиль (код 0) → авторизация есть, переходи к шагу 3.
- Иначе → ОСТАНОВИСЬ. Выведи пользователю команду и жди подтверждения:
  ```
  hh-applicant-tool -vv authorize '<телефон или email>' -p '<пароль>'
  # при капче: hh-applicant-tool authorize --manual
  ```
  Не продолжай, пока `hh-applicant-tool whoami` не вернёт код 0.

### Шаг 3. Dry-run валидация выдачи (перед боевым режимом)
```bash
hh-applicant-tool -vv apply-vacancies \
  --search "Java backend разработчик" \
  --excluded-filter "junior|php|python|fullstack|1c|стаж[её]р|\\bqa\\b|\\baqa\\b|\\bsdet\\b|quality assurance|qa automation|manual qa|test engineer|software tester|тестиров|инженер по тестированию" \
  --per-page 5 --total-pages 1 --dry-run
```
Покажи пользователю список вакансий. Если есть нерелевантные → скорректируй
`HH_SEARCH`/`HH_EXCLUDED` в `config.sh` и повтори dry-run. Дальше — только с согласия.

### Шаг 4. Установка расписания (идемпотентно)
```bash
bash "$REPO_DIR/scripts/setup_launchd.sh"
```
`setup_launchd.sh` сам делает `bootout` перед `bootstrap`, повторный запуск безопасен.
Критерий успеха:
```bash
launchctl list | grep -E "com\.hh\.(apply|reply|update)"
```

### Шаг 5. Верификация ручным запуском
```bash
launchctl kickstart -k gui/$(id -u)/com.hh.update
sleep 5
tail -n 30 ~/hh.log ~/hh.launchd.log
```
Успех: в логе появилась запись `update-resumes` без трейсбэков/ошибок авторизации.

## Изменение параметров
- Поиск/фильтр: редактируй `config.sh` (`HH_SEARCH`, `HH_EXCLUDED`). Перезагрузка не нужна —
  wrapper читает config при каждом запуске.
- Время/частота: редактируй `StartCalendarInterval` в нужном `.plist`, затем
  повторно `bash setup_launchd.sh` (перезагрузит агент).

## Диагностика
| Симптом | Причина / действие |
| --- | --- |
| В `hh.launchd.log` `No such file` | Проверь пути в локальном `.plist` или перегенерируй его через `setup_launchd.sh` |
| `whoami` падает после периода работы | Токен протух → `hh-applicant-tool refresh-token`, при неудаче — повторный `authorize` (точка останова, человек) |
| Агент не стартует по времени | Mac был выключен/спал; launchd выполнит при пробуждении. Проверь `launchctl print gui/$(id -u)/com.hh.apply` |
| Нужно полностью снять | `bash uninstall_launchd.sh` |

## Откат
```bash
bash "$REPO_DIR/scripts/uninstall_launchd.sh"
launchctl list | grep hh   # пусто = успех
```
