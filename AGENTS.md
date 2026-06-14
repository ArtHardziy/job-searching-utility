# Repository Guidelines

## Project Structure & Module Organization

This repository is a job-search automation workspace with public source files and private local state. Treat tracked Markdown files as public documentation and `scripts/` as operational infrastructure.

- `profile.md` is private local candidate state and must not be committed.
- `hh_resume.md` is private local resume copy and must not be committed.
- `hh-automation-setup.md` documents manual setup and operating notes for hh automation.
- `scripts/` contains launchd wrappers, configuration, install helpers, and public plist templates for automated hh workflows.
- `resume_en.docx`, `resume_ru.docx`, `resume_en.pdf`, and `resume_ru.pdf` are private generated or exported resume artifacts and must not be committed.

Keep public source documents at the repository root unless the content clearly belongs in a dedicated folder such as `letters/`, `templates/`, or `exports/`. Keep automation-related assets under `scripts/`. Use clear language or platform suffixes in file names, for example `cover_letter_java_backend.example.txt`, `linkedin_summary_en.md`, or `resume_en.template.md`.

## Build, Test, and Development Commands

There is no package manager or application build system configured. Useful local checks are document- and script-focused:

- `rg "term" .` searches all source documents quickly.
- `wc -w *.md` checks approximate document length.
- `bash -n scripts/*.sh` validates shell script syntax without executing anything.
- `sed -n '1,200p' scripts/config.sh` reviews the active hh automation configuration.
- `bash scripts/run_tests.sh` runs safe local tests without sending hh actions.
- `open resume_en.pdf` or `open resume_ru.pdf` previews local exported files on macOS.
- `bash scripts/run_apply.sh` runs the hh apply wrapper manually.
- `bash scripts/run_update.sh` runs the hh resume update wrapper manually.
- `bash scripts/run_ui.sh` starts the local hh Web UI on `127.0.0.1:8765`.
- `bash scripts/setup_launchd.sh` installs or reloads launchd agents.
- `bash scripts/uninstall_launchd.sh` removes launchd agents.

If you add a repeatable export workflow for resumes or letters, document it here and prefer a simple command such as `make export` or a script under `scripts/`.

To restart the local Web UI, check the listener with `lsof -nP -iTCP:8765 -sTCP:LISTEN`, stop the old PID with `kill <PID>`, then run `bash scripts/run_ui.sh` from the repository root. Verify it with `curl -I http://127.0.0.1:8765`.

## Coding Style & Naming Conventions

Use Markdown with ATX headings (`#`, `##`, `###`) and concise sections. Preserve the existing Russian-first style in `profile.md`, `hh_resume.md`, and automation docs unless producing an English-specific artifact. Prefer short paragraphs, bullet lists for scannable facts, and fenced code blocks for copy-paste commands or resume fields.

Use lowercase snake_case for new file names, with language or platform qualifiers where useful: `resume_en.md`, `hh_resume.md`, `linkedin_summary_en.md`.

For shell scripts:

- Use `#!/usr/bin/env bash` and keep `set -euo pipefail` in executable scripts.
- Centralize configurable values in `scripts/config.sh` instead of duplicating them across wrappers.
- Keep comments short and operational, focused on what to edit or verify.
- Preserve existing `launchd` label names such as `com.hh.apply` and `com.hh.update` unless intentionally migrating them everywhere.

## Testing Guidelines

No automated test suite is present. Before committing document changes, manually verify:

- Markdown renders cleanly in your editor or preview tool.
- Dates, compensation, contact details, and citizenship/work authorization are consistent across files.
- Generated DOCX/PDF exports match the latest Markdown source.

For exported resumes, open the PDF and inspect page breaks, typography, links, and contact information. Keep generated resume files local unless they are explicitly sanitized public examples.

Before committing automation changes, manually verify:

- `bash -n scripts/*.sh` passes.
- `bash scripts/run_tests.sh` passes when test-related code changes.
- Relevant paths, env vars, and launchd labels still match the current machine assumptions.
- If plist or wrapper behavior changed, run the affected script manually and confirm logs or command output look sane.

## Commit & Pull Request Guidelines

This directory may be used without an initialized Git repository, so no project-specific commit convention can be inferred. When Git is available, use concise, imperative commit messages such as `Update hh resume positioning`, `Refresh English resume export`, or `Adjust hh launchd schedule`.

Pull requests should describe the goal, list changed source files and regenerated exports, and call out sensitive changes such as salary, contact details, relocation constraints, personal positioning, or hh automation behavior.

## Security & Configuration Tips

This workspace may contain personal data and operational automation settings. Do not add private documents, scans, private addresses, credentials, tokens, cookies, auth state, local databases, generated exports, or employer-confidential details.

Never commit live hh credentials, `config/config.json`, personal tokens, real `letters/*.txt`, `exports/**`, resume artifacts, or machine-specific `.plist` files. When documenting commands, prefer placeholders for emails, phones, passwords, and home-directory paths.
