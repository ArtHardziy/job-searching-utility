# UI-001: Улучшить HH Control Room как инструмент мониторинга

## Статус

Draft

## Дата

2026-06-13

## Цель

Переделать текущую страницу `HH Control Room` так, чтобы она была удобным рабочим инструментом для анализа, мониторинга и ручного управления скриптами поиска работы на hh.ru.

Страница должна помогать быстро ответить на вопросы:

- работает ли автоматизация сейчас;
- когда и с каким результатом запускались `apply`, `reply`, `update`, `export`;
- свежие ли данные snapshot/export;
- есть ли ошибки в логах или failed jobs;
- что изменилось в активных откликах после последних запусков;
- какие действия нужно выполнить дальше.

## Контекст проекта

Основные файлы UI:

- `ui/index.html` - статическая структура страницы.
- `ui/assets/app.js` - клиентский рендеринг, состояние, fetch API, обработчики действий.
- `ui/assets/styles.css` - визуальный слой.
- `scripts/serve_hh_ui.py` - локальный сервер, API `/api/overview`, `/api/run/<task>`, `/api/artifact`, `/api/job-log/<job_id>`.

Текущие данные уже доступны из `/api/overview`:

- `config` - поиск, export dir, config dir, UI URL.
- `snapshot.metrics` - активные отклики, работодатели, резюме, контакты, пропуски, state counts, top employers, generated time.
- `snapshot.active_negotiations` - текущие активные переговоры/отклики.
- `snapshot.sqlite_stats` - recent contacts, skipped, skipped by reason.
- `history` - история экспортов из `history/hh_export_runs.csv`.
- `jobs.by_task` и `jobs.history` - статусы ручных запусков текущей UI-сессии.
- `launchd` - loaded status для launchd agents.
- `logs.hh` и `logs.launchd` - tail логов.
- `downloads` и `artifacts` - файлы экспорта и их preview.

## Текущая проблема

Сейчас UI содержит много полезных блоков, но верх страницы перегружен декоративным dashboard/export-catalog сценарием. Для мониторинга важнее сразу видеть health, jobs, stale/failed/error alerts, последние изменения и логи конкретного запуска.

Нужно сохранить существующие возможности, но поменять приоритеты и сделать интерфейс более операционным.

## Scope

### 1. Верхний health-center

Добавить в первый экран компактный блок состояния системы:

- общий статус: `OK`, `Running`, `Failed`, `Stale`, `Attention`;
- время последнего обновления UI;
- возраст snapshot;
- последний export generated time;
- running job, если есть;
- количество failed jobs в текущей сессии;
- launchd summary: сколько agents загружено из ожидаемых;
- количество найденных предупреждений.

Логику вычисления можно реализовать на frontend в `app.js`, используя текущий payload `/api/overview`.

### 2. Alert panel

Добавить панель предупреждений с понятными сообщениями и severity:

- snapshot отсутствует или старше выбранного порога;
- любой task имеет `last_run.status === "failed"`;
- любой task сейчас `running`;
- launchd agent не загружен;
- в `hh.log` или `hh.launchd.log` есть строки с `ERROR`, `Traceback`, `Exception`, `failed`, `permission denied`;
- экспортов нет;
- нет активных откликов после экспорта.

Панель должна быть видна выше Export Lab и artifact registry.

### 3. Job monitor

Сделать отдельный блок для запусков:

- карточки или таблица по `jobs.by_task`: task, status, started, finished, exit code, launchd loaded, ссылка на log;
- история последних запусков из `jobs.history`;
- при failed job показывать ссылку на `/api/job-log/<job_id>`;
- running job визуально выделять.

Текущие task-карточки можно оставить, но уплотнить: запуск задачи, статус, last run. Длинные описания не должны занимать главный фокус.

### 4. Pipeline analytics

Улучшить аналитические метрики:

- активные отклики;
- работодатели;
- контакты;
- пропуски;
- invitation/interview/response/discard с долями от общего числа;
- дельта активных откликов и работодателей к предыдущему export run, если история доступна.

Историю запусков показывать так, чтобы было понятно изменение между последним и предыдущим export.

### 5. Основная таблица активных вакансий

Поднять таблицу активных откликов выше Export Lab:

- поиск по работодателю, вакансии, резюме;
- фильтры по status/state;
- сортировка минимум по `updated_at`;
- ссылка на vacancy URL;
- показ количества строк после фильтра;
- sticky header или хотя бы хорошо читаемая таблица с horizontal scroll.

Можно переиспользовать существующую логику `renderNegotiationFilters`, `getFilteredNegotiations`, `renderStageTable`, но вывести ее как основной раздел, а не только внутри Export Lab.

### 6. Логи как диагностика

Поднять диагностику логов ближе к monitoring-сценарию:

- оставить `hh.log` и `hh.launchd.log`;
- подсвечивать подозрительные строки;
- добавить режим/кнопку `errors only` или отдельный список последних error lines;
- при failed task дать быстрый переход к job log.

### 7. Export Lab и Artifact Registry сделать вторичными

Сохранить существующие возможности:

- interactive export preview;
- artifact filters/search/preview;
- quick download links.

Но визуально и по порядку страницы они должны идти после health, jobs, pipeline analytics и diagnostics.

### 8. Визуальный стиль

Сместить UI от декоративного glass cockpit к более плотной monitoring console:

- уменьшить визуальный шум от ambient scene/particles;
- повысить контраст таблиц и логов;
- сократить крупные радиусы и тени;
- сделать sticky/top toolbar или компактный header;
- сохранить аккуратный внешний вид без маркетингового hero.

Не ломать responsive layout для ширины меньше 760px.

## Ограничения

- Не добавлять frontend build system и внешние зависимости.
- Сохранить vanilla HTML/CSS/JS.
- Не ломать существующие API routes.
- Не удалять Export Lab и Artifact Registry, если их можно переиспользовать ниже по странице.
- Не менять shell automation behavior без отдельной причины.
- Не коммитить личные секреты, токены, config JSON или приватные данные.

## Acceptance Criteria

- Первый экран показывает операционный статус системы и ключевые риски без скролла на desktop.
- Пользователь может понять, какая задача сейчас running/failed/success, за 5-10 секунд.
- Failed/stale/log-error состояния визуально заметны.
- Активные вакансии можно фильтровать и анализировать без перехода в Export Lab.
- Export Lab и Artifact Registry по-прежнему работают.
- `/api/run/<task>`, `/api/overview`, `/api/artifact`, `/api/job-log/<job_id>` продолжают использоваться корректно.
- UI остается usable на mobile viewport.

## Проверки

Выполнить после изменений:

```bash
bash -n scripts/*.sh
python3 -m py_compile scripts/serve_hh_ui.py
```

Запустить локальный UI:

```bash
bash scripts/run_ui.sh
```

Проверить вручную:

- открыть `http://127.0.0.1:8765`;
- нажать `Обновить сейчас`;
- убедиться, что health, alerts, jobs, negotiations, logs рендерятся;
- открыть несколько artifact previews;
- проверить mobile layout через browser devtools или узкое окно.

## Suggested Implementation Plan

1. Добавить новые DOM-контейнеры в `ui/index.html`: health summary, alerts, job monitor, main negotiations analytics/table.
2. В `ui/assets/app.js` добавить helper-функции:
   - `buildHealthSummary(data)`;
   - `buildAlerts(data)`;
   - `renderHealth(data)`;
   - `renderAlerts(data)`;
   - `renderJobMonitor(data.jobs, data.launchd)`;
   - `renderMainNegotiations(data)`.
3. Переиспользовать существующие format helpers и filtering state.
4. Переставить порядок секций: operations first, exports/artifacts later.
5. Упростить CSS palette/layout для monitoring console.
6. Проверить, что existing export/artifact code не регрессировал.

## Notes

Текущий UI уже содержит большую часть нужных данных. Основной выигрыш должен прийти от переразметки, новых вычисляемых индикаторов и более строгой визуальной иерархии, а не от переписывания backend.
