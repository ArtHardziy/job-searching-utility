# Автоматизация поиска работы на hh.ru — hh-applicant-tool

Инструмент: **s3rgeym/hh-applicant-tool** (CLI + API).
Работает в гибридном режиме через API hh и веб-версию для действий, которых
нет в API.

> ⚠️ Автоматические отклики формально нарушают правила hh.ru. Риск ограничения аккаунта ненулевой. Дневной лимит — ~200 откликов с одного аккаунта (до ~400 при двух SIM/аккаунтах). Используешь на свой страх и риск.

---

## 1. Установка (macOS)

Нужен Python ≥ 3.11 (`python3 --version`). Если старее — поставь через `brew install python@3.12` или `pyenv`.

Рекомендуемый способ — через `pipx` (изолированное окружение):

```bash
# pipx, если ещё нет
brew install pipx
pipx ensurepath

# сам инструмент. playwright — для веб-режима, pillow — для капчи
pipx install 'hh-applicant-tool[playwright,pillow]'

# доустановить браузер playwright и зависимости
hh-applicant-tool install
```

Проверка:
```bash
hh-applicant-tool -h
```

---

## 2. Авторизация

```bash
# по логину/паролю
hh-applicant-tool -vv authorize '<телефон/email>' -p '<пароль>'

# проверить, что зашло
hh-applicant-tool whoami
```

Токены сохранятся в `config/config.json` (выдаются на 2 недели, обновляются автоматически).
Ручное обновление при необходимости: `hh-applicant-tool refresh-token`.

Если автоматический вход не проходит — ручной режим (капча выводится в терминал):
```bash
hh-applicant-tool authorize --manual
# или, если терминал поддерживает графику:
hh-applicant-tool authorize --use-kitty
```

---

## 3. Первый прогон — ОБЯЗАТЕЛЬНО в dry-run

Сначала смотрим, на что бот собирается откликаться, ничего не отправляя (`--dry-run`).
Пример для backend-поиска:

```bash
hh-applicant-tool -vv apply-vacancies \
  --search "Java backend разработчик" \
  --excluded-filter "junior|php|python|fullstack|1c|стаж[её]р|\\bqa\\b|\\baqa\\b|\\bsdet\\b|quality assurance|qa automation|manual qa|test engineer|software tester|тестиров|инженер по тестированию" \
  --per-page 5 --total-pages 1 \
  --dry-run
```

Покрути `--search` и `--excluded-filter`, пока в выдаче не останутся только релевантные вакансии.
Полезные варианты поиска: `"Kotlin backend"`, `"Java Spring"`,
`"backend инженер Java Kotlin"`.

---

## 4. Локация «у моря»

hh-фильтрация по региону задаётся через поиск/параметры. Приморские регионы РФ:
Сочи / Краснодарский край, Калининград, Владивосток, Севастополь, Крым.
Удобно держать несколько профилей-конфигов под разные города и гонять отдельными запусками.
Точную фильтрацию по `area` можно собрать через `hh-applicant-tool call-api` (доступ ко всем методам API hh).

Для региональной стратегии можно добавлять в `--search` слова `удалённо` или
`remote`, а точную фильтрацию по `area` собрать через `hh-applicant-tool call-api`.

---

## 5. Боевой запуск

```bash
# реальная рассылка откликов
hh-applicant-tool apply-vacancies --search "Java backend" --excluded-filter "junior|php|python|\\bqa\\b|тестиров"

# обновить дату всех резюме (бесплатный аналог «Продвижения»)
hh-applicant-tool update-resumes

# ответить/написать в чаты работодателей (по шаблону)
hh-applicant-tool reply-employers

# ответить только на приглашения за последние 7 дней
hh-applicant-tool reply-employers --only-invitations --period 7 \
  -m "Здравствуйте. Спасибо за сообщение. Вакансия выглядит релевантной, готов обсудить детали."

# логи в реальном времени
hh-applicant-tool log -f
```

Когда подходящие вакансии заканчиваются (видно по логу) — клонируешь резюме, делаешь копию активной и откликаешься по второму кругу.

---

## 6. Автоматизация по расписанию (cron)

Подъём резюме раз в 4 часа + ежедневная рассылка утром:

```cron
# crontab -e
0 */4 * * *  $HOME/.local/bin/hh-applicant-tool update-resumes >> $HOME/hh.log 2>&1
30 9 * * *   $HOME/.local/bin/hh-applicant-tool apply-vacancies --search "Java backend" --excluded-filter "junior|php|python|\\bqa\\b|тестиров" >> $HOME/hh.log 2>&1
```

(Путь к бинарю уточни: `which hh-applicant-tool`.)
На macOS cron может требовать Full Disk Access для `cron` в System Settings → Privacy.

---

## 7. AI-фильтрация и письма (опционально)

AI отсеивает неподходящие вакансии и генерит сопроводительные (OpenAI-совместимый API):

```bash
hh-applicant-tool apply-vacancies -f --ai
```

Два режима фильтра: `heavy` (полный анализ резюме vs вакансия) и `light` (по названию + ключевым навыкам).
Ключ и модель задаются в конфиге (`hh-applicant-tool config -e`).
Пропущенные AI/фильтром вакансии складываются в БД с причиной — удобно анализировать.

> Совет автора: генерить письма в каждый отклик смысла мало (их редко читают) — дешевле шаблоны сообщений. AI лучше пускать на **фильтрацию**, чтобы не жечь дневной лимит на нерелевантное.

---

## 8. Что уже автоматизировано в этом репозитории

В `scripts/` лежит обвязка над `hh-applicant-tool`:

- `run_apply.sh` отправляет отклики по расписанию и автоматически прикладывает
  сопроводительное из `letters/hh_cover_letter.txt`.
- `run_reply.sh` отвечает работодателям по расписанию только на приглашения по
  шаблону из `letters/hh_reply_message.txt` или через AI, если включишь это в
  `scripts/config.sh`.
- `export_stats.sh` и `export_hh_stats.py` после каждого запуска любого wrapper-а
  сохраняют snapshot в `exports/`, строят dashboard `exports/index.html`,
  обновляют CSV-агрегаты и добавляют запись в историю `exports/history/`.
- `run_ui.sh` и `serve_hh_ui.py` поднимают локальную UI на `http://127.0.0.1:8765`
  для просмотра статистики, логов и ручного запуска `apply/reply/update/export`.

Запустить вручную:

```bash
bash scripts/run_apply.sh
bash scripts/run_reply.sh
bash scripts/export_stats.sh
bash scripts/run_ui.sh
open exports/index.html
```

Ключевые параметры лежат в `scripts/config.sh`:

```bash
HH_LETTER_FILE="$REPO_DIR/letters/hh_cover_letter.txt"
HH_REPLY_ONLY_INVITATIONS="1"
HH_REPLY_PERIOD_DAYS="7"
HH_REPLY_USE_AI="0"
```

Важно: в автоответах безопаснее оставаться в шаблонном режиме и отвечать только
на приглашения. Полный AI-автопилот в переписке легко начинает вести себя
слишком роботизированно или шлёт лишние сообщения.

Для анализа:

- `exports/index.html` — удобный локальный dashboard для просмотра глазами.
- `http://127.0.0.1:8765` — более удобная локальная control-room UI с кнопками
  запуска automation wrappers и хвостами логов.
- `exports/hh_active_negotiations.csv` — плоская выгрузка текущих активных откликов.
- `exports/hh_state_counts.csv`, `exports/hh_employer_counts.csv`,
  `exports/hh_resume_counts.csv`, `exports/hh_skipped_by_reason.csv` —
  агрегаты для Excel/Google Sheets.
- `exports/history/hh_export_runs.csv` — история всех запусков для динамики.
- `exports/history/*_hh_snapshot.json` — полные архивные snapshot-файлы по времени.

Реальные `exports/`, резюме, письма, config, токены, cookies, БД и логи являются
локальным приватным состоянием и не коммитятся. Для публичного репозитория
используются только `.example` и `.template` файлы.

---

## Полезные команды

| Команда | Назначение |
| --- | --- |
| `whoami` | проверить авторизацию |
| `apply-vacancies` | рассылка откликов |
| `update-resumes` | обновить дату резюме |
| `reply-employers` | сообщения в чаты работодателей |
| `config -e` | редактировать конфиг |
| `config -s proxy_url socks5h://localhost:1080` | задать прокси |
| `query 'select count(*) from vacancy_contacts;'` | SQL по локальной БД контактов |
| `call-api` | произвольный вызов любого метода hh API |
| `log -f` | логи в реальном времени |

Данные: токены — `config/config.json`, логи — `config/log.txt`, БД — `config/data`.

---

## Где смотреть
- Репозиторий: https://github.com/s3rgeym/hh-applicant-tool
- Официальное API hh: https://github.com/hhru/api
- Telegram-канал инструмента: https://t.me/hh_applicant_tool

> README автора содержит много обсценной лексики — на работу инструмента это не влияет, но имей в виду при чтении.
