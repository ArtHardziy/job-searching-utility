# MIG-001: Подготовить проект к публичному GitHub-репозиторию без потери локальной работоспособности

## Статус

Draft

## Дата

2026-06-13

## Цель

Мигрировать текущий проект `sea-job-hunter` так, чтобы его можно было безопасно хранить и развивать в публичном GitHub-репозитории, при этом локальная рабочая копия должна остаться полностью пригодной для ежедневного использования:

- hh automation продолжает запускаться через существующие wrapper-скрипты;
- локальные письма, резюме, exports, история откликов, токены, логи и настройки не удаляются физически;
- в публичный git попадает только код, UI, документация без персональных данных и шаблоны конфигурации;
- будущие изменения кода и улучшения UI можно коммитить и пушить без риска случайно опубликовать личные данные.

## Ключевой принцип миграции

Нужно разделить проект на два слоя:

1. **Public tracked layer** - файлы, которые можно хранить в GitHub:
   - код automation wrappers;
   - UI;
   - документация без личных данных;
   - `.example` и `.template` файлы;
   - агентские ТЗ без PII.

2. **Private local state layer** - файлы, которые остаются на диске, используются проектом, но не отслеживаются git:
   - `profile.md`;
   - `hh_resume.md`;
   - `resume_*.docx`;
   - `resume_*.pdf`;
   - реальные `letters/*.txt`;
   - `exports/**`;
   - реальные hh config/token/db/log файлы;
   - machine-specific `.plist`, если в них есть абсолютные пути.

Критично: приватные файлы нельзя удалять из рабочей директории обычным `rm`, если они нужны пользователю. Их нужно убрать только из git index через `git rm --cached` после добавления в `.gitignore`.

## Текущее состояние и риски

Репозиторий уже инициализирован, текущий root commit содержит приватные данные. Пушить текущую историю нельзя.

Root commit проверять командой:

```bash
git rev-list --max-parents=0 HEAD
```

Найденные классы данных, которые нельзя публиковать:

- `profile.md` - email, телефон, город, GitHub, гражданство, семья, релокационные ограничения, доход, личные обстоятельства.
- `hh_resume.md` - зарплата, город, гражданство, разрешения на работу, подробное резюме.
- `resume_en.docx`, `resume_ru.docx`, `resume_en.pdf`, `resume_ru.pdf` - персональные резюме.
- `letters/hh_cover_letter.txt`, `letters/hh_reply_message.txt` - реальные тексты от имени пользователя и текущего работодателя.
- `exports/**` - история откликов, работодатели, вакансии, статусы, `negotiation_id`, contacts, телефоны работодателей, dashboard snapshots.
- `scripts/com.hh.*.plist` - абсолютные пути к локальному home/project directory, пригодны локально, но не публичны в текущем виде.
- Документация содержит абсолютные пути и команды, завязанные на локальную машину.

По предварительному скану реальные API keys, access tokens, refresh tokens или пароли в рабочем дереве не найдены, но перед финальным push обязательно выполнить повторный secret scan.

## Non-Goals

- Не переписывать бизнес-логику hh automation без необходимости.
- Не менять поведение `run_apply.sh`, `run_reply.sh`, `run_update.sh`, `export_stats.sh`, если это не требуется для разделения public/private слоев.
- Не удалять приватные локальные файлы пользователя.
- Не пушить проект до очистки истории.
- Не включать в публичный репозиторий generated exports, реальные резюме и живые письма.

## Требования к конечному состоянию

### Git и история

- В публичной истории не должно быть приватных файлов.
- Так как приватные файлы уже есть в root commit, нужно переписать локальную историю до первого push.
- Допустимые варианты:
  - пересобрать root commit после очистки index;
  - либо создать новый чистый orphan branch и сделать новый initial commit.
- Нельзя решать задачу простым вторым коммитом с удалением приватных файлов: GitHub всё равно получит приватные данные в истории.

### .gitignore

Расширить `.gitignore` минимум такими правилами:

```gitignore
# Python/runtime
*.pyc
__pycache__/
.DS_Store

# Private candidate data
profile.md
hh_resume.md
resume_*.docx
resume_*.pdf

# Private message templates
letters/*.txt
!letters/*.example.txt

# Generated hh exports and local run logs
exports/
*.log
*.jsonl

# hh-applicant-tool local secrets/state
config/
config.json
data/
*.sqlite
*.sqlite3
*.db

# Local secrets and auth state
.env
.env.*
*.pem
*.key
*.p12
*.pfx
*cookie*
*cookies*
*session*
*auth-state*
storage_state*.json

# Local machine launchd files
scripts/com.hh.*.plist
!scripts/com.hh.*.plist.template
```

Если какие-то правила конфликтуют с нужными публичными файлами, сохранить публичные файлы через negation patterns.

### Публичные шаблоны

Создать публичные шаблоны:

- `letters/hh_cover_letter.example.txt`
- `letters/hh_reply_message.example.txt`
- `scripts/com.hh.apply.plist.template`
- `scripts/com.hh.reply.plist.template`
- `scripts/com.hh.update.plist.template`

В шаблонах использовать только placeholders:

- `<repo-path>`;
- `<home-dir>`;
- `<hh-log-path>`;
- `<candidate-first-name>`;
- `<current-company>`;
- `<resume-url>`;
- `<employer-name>`;
- `<vacancy-name>`.

Не использовать реальные email, телефон, имя супруги, зарплату, гражданство, текущий доход, точные приватные ограничения.

### Документация

Санитизировать публичные документы:

- `scripts/README.md`
- `scripts/AGENT_RUNBOOK.md`
- `hh-automation-setup.md`
- `AGENTS.md`, если требуется

Правила санитарной правки:

- заменить абсолютный путь текущего проекта на `<repo-path>` или `$REPO_DIR`;
- заменить абсолютные пути внутри home directory на `$HOME/...` или placeholder;
- все credentials показывать только как `<телефон/email>`, `<пароль>`, `<token>`;
- не описывать реальные доходы, семейные детали, документы и ограничения;
- оставить предупреждения о рисках hh automation, но без личного контекста;
- явно указать, что реальные `exports/`, резюме, письма и config не коммитятся.

### Локальная работоспособность

После миграции пользователь должен иметь возможность продолжить работу без восстановления из бэкапа:

- реальные `profile.md`, `hh_resume.md`, `resume_*.pdf`, `resume_*.docx`, `letters/*.txt`, `exports/**` остаются на диске;
- wrapper-скрипты по-прежнему читают реальные `letters/hh_cover_letter.txt` и `letters/hh_reply_message.txt`;
- `scripts/config.sh` по-прежнему задает дефолты через `$HOME` и `$REPO_DIR`;
- существующие локальные `.plist` могут остаться на диске, но должны быть ignored git;
- если `.plist` убираются из git index, setup flow должен уметь использовать template или генерировать plist для текущей машины.

Предпочтительный подход для `.plist`:

1. Оставить реальные `scripts/com.hh.*.plist` локально и добавить их в `.gitignore`.
2. Добавить публичные `scripts/com.hh.*.plist.template`.
3. Обновить `scripts/setup_launchd.sh`, чтобы он:
   - если локальный `scripts/com.hh.apply.plist` существует, использует его;
   - если локального plist нет, генерирует его из `.template`, подставляя текущий `REPO_DIR` и `$HOME`.

Если генерация слишком рискованна для первого этапа, допустимо оставить ручную инструкцию в README: скопировать `.template` в `.plist` и заменить placeholders. Но лучше автоматизировать генерацию, чтобы новый clone был проще запускать.

## Пошаговый план для агента

### Шаг 1. Зафиксировать текущее состояние

Выполнить:

```bash
git status --short --branch
git log --oneline --max-count=5
git ls-files
```

Убедиться, что нет незамеченных пользовательских изменений. Если есть unrelated изменения, не затирать их.

### Шаг 1.1. Сделать локальную страховочную копию приватного состояния

Перед любыми операциями с git index/history создать локальную backup-копию приватного state вне git working tree. Нельзя использовать `rm` для приватных файлов.

Рекомендуемый вариант:

```bash
mkdir -p ../sea-job-hunter-private-backup
cp -p profile.md hh_resume.md ../sea-job-hunter-private-backup/ 2>/dev/null || true
cp -p resume_*.docx resume_*.pdf ../sea-job-hunter-private-backup/ 2>/dev/null || true
mkdir -p ../sea-job-hunter-private-backup/letters
cp -p letters/*.txt ../sea-job-hunter-private-backup/letters/ 2>/dev/null || true
mkdir -p ../sea-job-hunter-private-backup/scripts
cp -p scripts/com.hh.*.plist ../sea-job-hunter-private-backup/scripts/ 2>/dev/null || true
```

Для `exports/` достаточно проверить наличие и размер, потому что каталог может быть большим:

```bash
test -d exports && du -sh exports
find . -maxdepth 2 \( -name "profile.md" -o -name "hh_resume.md" -o -name "resume_*.pdf" -o -name "resume_*.docx" \) -print
find letters -maxdepth 1 -name "*.txt" -print
find scripts -maxdepth 1 -name "com.hh.*.plist" -print
```

Если backup-команды не сработали или приватные файлы не найдены, остановиться и уточнить у пользователя, какие файлы нужно сохранить.

### Шаг 2. Обновить `.gitignore`

Добавить правила из раздела `.gitignore`.

Проверить:

```bash
git check-ignore -v profile.md hh_resume.md resume_en.pdf letters/hh_cover_letter.txt exports/index.html
git check-ignore -v letters/hh_cover_letter.example.txt scripts/com.hh.apply.plist.template
```

Ожидание:

- приватные файлы игнорируются;
- `.example` и `.template` файлы не игнорируются.

### Шаг 3. Создать публичные шаблоны

Создать example/template файлы без персональных данных.

Проверить:

```bash
rg -n -i "([A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}|\\+?[0-9][0-9 ()_.-]{8,}[0-9]|<absolute-home-path-pattern>|[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\\.|RUB)|паспорт|гражданств|ВНЖ|семь[яи]|супруг|супруга|жена|муж)" letters scripts/*.template
```

Ожидание: нет совпадений, кроме безопасных технических упоминаний, если они явно нужны и не PII.

### Шаг 4. Санитизировать документацию

Заменить локальные пути и персональный контекст.

Проверить:

```bash
rg -n -i "([A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}|\\+?[0-9][0-9 ()_.-]{8,}[0-9]|<absolute-home-path-pattern>|[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\\.|RUB)|текущий доход|паспорт|гражданств|ВНЖ|семь[яи]|супруг|супруга|жена|муж)" AGENTS.md hh-automation-setup.md scripts/README.md scripts/AGENT_RUNBOOK.md
```

Ожидание: нет совпадений.

Если слово `гражданство` осталось только в общем предупреждении "не коммитить гражданство/документы", это допустимо.

### Шаг 5. Убрать приватные файлы из git index, не удаляя с диска

Выполнить только после `.gitignore`:

```bash
git rm --cached profile.md hh_resume.md
git rm --cached resume_en.docx resume_en.pdf resume_ru.docx resume_ru.pdf
git rm --cached letters/hh_cover_letter.txt letters/hh_reply_message.txt
git rm --cached -r exports
git rm --cached scripts/com.hh.apply.plist scripts/com.hh.reply.plist scripts/com.hh.update.plist
```

Важно: использовать `--cached`, чтобы файлы остались локально.

Проверить:

```bash
test -f profile.md
test -f letters/hh_cover_letter.txt
test -d exports
git status --short
```

Ожидание:

- приватные файлы физически существуют;
- git показывает их как removed from index или вообще игнорирует после commit/amend;
- новые example/template файлы staged/unstaged как публичные.

### Шаг 6. Проверить работоспособность проекта

Выполнить безопасные проверки:

```bash
bash -n scripts/*.sh
python3 -m py_compile scripts/export_hh_stats.py scripts/hh_apply_with_patch.py scripts/hh_reply_with_patch.py scripts/serve_hh_ui.py
```

Не запускать реальные hh apply/reply/update без отдельного согласия пользователя.

Если менялся `setup_launchd.sh`, проверить dry behavior чтением/синтаксисом. Не устанавливать launchd агенты без согласия.

### Шаг 7. Secret/PII scan перед переписью истории

Выполнить:

```bash
git status --short
git ls-files
rg -n -i "(api[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token|authorization|bearer|cookie|session|password|пароль)" .
rg -n -i "([A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}|\\+?[0-9][0-9 ()_.-]{8,}[0-9]|<absolute-home-path-pattern>|[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\\.|RUB)|текущий доход|паспорт|гражданств|ВНЖ|семь[яи]|супруг|супруга|жена|муж|домашн.*животн|собак)" .
```

Проверять именно public tracked files:

```bash
git grep -n -i "api_key\\|secret\\|token\\|password\\|access_token\\|refresh_token\\|bearer\\|cookie\\|session\\|<absolute-home-path-pattern>" -- .
git grep -n -E "([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}|\\+?[0-9][0-9 ()_.-]{8,}[0-9]|[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\\.|RUB))" -- .
```

Ожидание: в tracked files нет секретов и PII.

### Шаг 8. Переписать историю до первого публичного commit

Так как репозиторий ещё не должен быть запушен, допустимо переписать local history.

Вариант A, если root commit один:

```bash
git add .gitignore AGENTS.md agent_tasks scripts ui hh-automation-setup.md letters/*.example.txt
git diff --cached --name-only
git ls-files
git commit --amend --no-edit
```

Но перед этим убедиться, что приватные файлы removed from index. В выводе `git diff --cached --name-only` и `git ls-files` не должно быть `exports/**`, `profile.md`, `hh_resume.md`, `resume_*`, реальных `letters/*.txt`, реальных `scripts/com.hh.*.plist`.

Вариант B, более чистый и предпочтительный:

```bash
git switch --orphan public-main
git rm -r --cached .
git add .gitignore AGENTS.md agent_tasks scripts ui hh-automation-setup.md letters/*.example.txt
git diff --cached --name-only
git ls-files --stage
git commit -m "Initial public project state"
git branch -D main
git branch -m main
```

Перед `git commit` и перед `git branch -D main` обязательно убедиться, что приватные файлы физически остались на диске и игнорируются. Это операция с историей; если агент не уверен, остановиться и запросить подтверждение пользователя.

Проверка перед commit для обоих вариантов:

```bash
git diff --cached --name-only | rg "^(exports/|profile\\.md|hh_resume\\.md|resume_.*\\.(docx|pdf)|letters/.*\\.txt|scripts/com\\.hh\\..*\\.plist)$" && exit 1 || true
test -f profile.md
test -f letters/hh_cover_letter.txt
test -d exports
```

### Шаг 9. Финальная проверка

```bash
git status --short --branch
git ls-files
git log --oneline --stat --max-count=1
git grep -n -i "api_key\\|secret\\|access_token\\|refresh_token\\|bearer\\|cookie\\|session\\|<absolute-home-path-pattern>" -- .
git grep -n -E "([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}|\\+?[0-9][0-9 ()_.-]{8,}[0-9]|[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\\.|RUB))" -- .
```

Ожидание:

- в `git ls-files` нет `exports/**`, `profile.md`, `hh_resume.md`, `resume_*`, реальных `letters/*.txt`, реальных `scripts/com.hh.*.plist`;
- локально эти файлы всё ещё существуют;
- `git grep` не находит секреты/PII в tracked files;
- bash/python checks проходят.

### Шаг 10. Настроить remote и push

После подтверждения пользователя:

```bash
git remote add origin <public-github-repo-url>
git push -u origin main
```

Если remote уже есть:

```bash
git remote -v
git push -u origin main
```

Не выполнять `git push --force`, если remote уже содержит историю, без явного подтверждения пользователя.

## Acceptance Criteria

- Публичный git содержит только безопасные файлы.
- Локальные приватные файлы не удалены и используются проектом как раньше.
- `bash -n scripts/*.sh` проходит.
- `python3 -m py_compile ...` проходит для Python-скриптов.
- `git grep` по tracked files не находит PII/secrets.
- `git ls-files` не содержит приватные документы, generated exports, реальные письма и локальные plist.
- Новый clone публичного repo имеет понятные `.example`/`.template` файлы и инструкции, как создать локальные приватные файлы.
- Текущая рабочая копия пользователя может продолжить запускать `bash scripts/run_ui.sh`, `bash scripts/export_stats.sh` и существующие automation wrappers.

## Важные запреты для агента

- Не удалять приватные файлы через `rm`.
- Не коммитить `exports/**`.
- Не коммитить реальные резюме и профиль.
- Не коммитить реальные письма.
- Не коммитить токены, cookies, `config/config.json`, SQLite DB, логи.
- Не пушить до финального secret/PII scan.
- Не запускать реальные `run_apply.sh`, `run_reply.sh`, `run_update.sh` без отдельного согласия.
- Не делать destructive git operations без понимания текущего состояния и, при сомнении, без подтверждения пользователя.

## Рекомендуемая структура после миграции

```text
.
├── .gitignore
├── AGENTS.md
├── hh-automation-setup.md
├── agent_tasks/
├── letters/
│   ├── hh_cover_letter.example.txt
│   └── hh_reply_message.example.txt
├── scripts/
│   ├── *.sh
│   ├── *.py
│   ├── *.plist.template
│   ├── README.md
│   └── AGENT_RUNBOOK.md
└── ui/
    ├── index.html
    └── assets/
```

Локально, но не в git, рядом могут существовать:

```text
profile.md
hh_resume.md
resume_en.docx
resume_en.pdf
resume_ru.docx
resume_ru.pdf
letters/hh_cover_letter.txt
letters/hh_reply_message.txt
exports/
scripts/com.hh.apply.plist
scripts/com.hh.reply.plist
scripts/com.hh.update.plist
```
