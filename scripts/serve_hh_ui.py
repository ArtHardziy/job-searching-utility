#!/usr/bin/env python3
"""Local UI server for HH automation stats and manual task runs."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shlex
import subprocess
import threading
from collections import Counter
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


REPO_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_DIR / "scripts"
UI_DIR = REPO_DIR / "ui"
CONFIG_PATH = SCRIPTS_DIR / "config.sh"

DEFAULT_CONFIG = {
    "HH_CONFIG_DIR": str(Path.home() / "Library/Application Support/hh-applicant-tool"),
    "HH_EXPORT_DIR": str(REPO_DIR / "exports"),
    "HH_LOG": str(Path.home() / "hh.log"),
    "HH_UI_HOST": "127.0.0.1",
    "HH_UI_PORT": "8765",
    "HH_SEARCH": "Java backend",
    "HH_REPLY_ONLY_INVITATIONS": "1",
}

TASK_DEFS = {
    "apply": {
        "label": "Отклики",
        "description": "Отправить отклики по текущему поисковому фильтру.",
        "script": SCRIPTS_DIR / "run_apply.sh",
        "accent": "sun",
    },
    "reply": {
        "label": "Переписка",
        "description": "Ответить работодателям по текущим правилам и шаблонам.",
        "script": SCRIPTS_DIR / "run_reply.sh",
        "accent": "sea",
    },
    "update": {
        "label": "Поднять резюме",
        "description": "Обновить дату резюме через hh-applicant-tool.",
        "script": SCRIPTS_DIR / "run_update.sh",
        "accent": "mint",
    },
    "export": {
        "label": "Обновить статистику",
        "description": "Пересобрать snapshot, CSV-агрегаты и dashboard.",
        "script": SCRIPTS_DIR / "export_stats.sh",
        "accent": "night",
    },
}

ARTIFACT_GROUPS = {
    "current": "Текущий экспорт",
    "history": "История",
    "jobs": "Логи запусков",
    "other": "Прочее",
}

ARTIFACT_KIND_LABELS = {
    "csv": "CSV",
    "json": "JSON",
    "jsonl": "JSONL",
    "html": "HTML",
    "markdown": "Markdown",
    "text": "Text",
    "binary": "Binary",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve local HH automation UI on localhost."
    )
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    return parser.parse_args()


def iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_tail(path: Path, limit: int = 120) -> list[str]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        return list(deque((line.rstrip("\n") for line in fh), maxlen=limit))


def read_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_shell_config() -> dict[str, str]:
    if not CONFIG_PATH.exists():
        return DEFAULT_CONFIG.copy()

    fields = [
        "HH_CONFIG_DIR",
        "HH_EXPORT_DIR",
        "HH_LOG",
        "HH_UI_HOST",
        "HH_UI_PORT",
        "HH_SEARCH",
        "HH_REPLY_ONLY_INVITATIONS",
    ]
    quoted_fields = " ".join(shlex.quote(field) for field in fields)
    shell_command = (
        f"source {shlex.quote(str(CONFIG_PATH))}\n"
        f"for key in {quoted_fields}; do\n"
        '  printf "%s=%s\\n" "$key" "${!key}"\n'
        "done\n"
    )

    config = DEFAULT_CONFIG.copy()
    try:
        result = subprocess.run(
            ["bash", "-lc", shell_command],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(REPO_DIR),
        )
    except subprocess.SubprocessError:
        return config

    for line in result.stdout.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        config[key] = value
    return config


def load_launchd_status() -> dict[str, Any]:
    labels = {
        "apply": "com.hh.apply",
        "reply": "com.hh.reply",
        "update": "com.hh.update",
    }
    summary: dict[str, Any] = {}
    try:
        result = subprocess.run(
            ["launchctl", "list"],
            check=True,
            capture_output=True,
            text=True,
        )
        output = result.stdout
    except (FileNotFoundError, subprocess.SubprocessError):
        return {name: {"loaded": False, "label": label} for name, label in labels.items()}

    for name, label in labels.items():
        summary[name] = {
            "loaded": label in output,
            "label": label,
        }
    return summary


def format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def artifact_group(relative_path: str) -> str:
    path = Path(relative_path)
    if path.parts[:1] == ("history",):
        return "history"
    if path.parts[:1] == ("ui_jobs",):
        return "jobs"
    if len(path.parts) == 1:
        return "current"
    return "other"


def artifact_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".json":
        return "json"
    if suffix == ".jsonl":
        return "jsonl"
    if suffix == ".html":
        return "html"
    if suffix == ".md":
        return "markdown"
    if suffix in {".log", ".txt", ".yaml", ".yml"}:
        return "text"
    return "binary"


def build_downloads(export_dir: Path) -> list[dict[str, str]]:
    items = [
        ("Dashboard HTML", "index.html"),
        ("Активные отклики CSV", "hh_active_negotiations.csv"),
        ("Активные отклики JSON", "hh_active_negotiations.json"),
        ("Snapshot JSON", "hh_snapshot.json"),
        ("Статусы CSV", "hh_state_counts.csv"),
        ("Работодатели CSV", "hh_employer_counts.csv"),
        ("Резюме CSV", "hh_resume_counts.csv"),
        ("Причины пропусков CSV", "hh_skipped_by_reason.csv"),
        ("История запусков CSV", "history/hh_export_runs.csv"),
    ]
    return [
        {"label": label, "href": f"/exports/{relative_path}"}
        for label, relative_path in items
        if (export_dir / relative_path).exists()
    ]


def build_artifact_catalog(export_dir: Path) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    group_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()
    total_size = 0
    group_order = {"current": 0, "history": 1, "jobs": 2, "other": 3}

    if export_dir.exists():
        for path in sorted(export_dir.rglob("*")):
            if not path.is_file():
                continue
            stat = path.stat()
            relative_path = path.relative_to(export_dir).as_posix()
            group_key = artifact_group(relative_path)
            kind_key = artifact_kind(path)
            total_size += stat.st_size
            group_counts[group_key] += 1
            kind_counts[kind_key] += 1
            items.append(
                {
                    "name": path.name,
                    "relative_path": relative_path,
                    "href": f"/exports/{relative_path}",
                    "group_key": group_key,
                    "group_label": ARTIFACT_GROUPS[group_key],
                    "kind_key": kind_key,
                    "kind_label": ARTIFACT_KIND_LABELS[kind_key],
                    "size_bytes": stat.st_size,
                    "size_human": format_bytes(stat.st_size),
                    "modified_at": datetime.fromtimestamp(stat.st_mtime)
                    .astimezone()
                    .isoformat(timespec="seconds"),
                    "previewable": kind_key != "binary",
                }
            )

    items.sort(
        key=lambda item: (
            group_order.get(str(item["group_key"]), 99),
            str(item["relative_path"]),
        )
    )

    return {
        "summary": {
            "total_files": len(items),
            "total_size_bytes": total_size,
            "total_size_human": format_bytes(total_size),
            "groups": [
                {
                    "key": key,
                    "label": label,
                    "total": group_counts.get(key, 0),
                }
                for key, label in ARTIFACT_GROUPS.items()
                if group_counts.get(key, 0) > 0
            ],
            "kinds": [
                {
                    "key": key,
                    "label": ARTIFACT_KIND_LABELS[key],
                    "total": total,
                }
                for key, total in sorted(
                    kind_counts.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ],
        },
        "items": items,
    }


def resolve_export_path(export_dir: Path, relative_path: str) -> tuple[Path, str]:
    cleaned = relative_path.lstrip("/")
    resolved = (export_dir / cleaned).resolve()
    export_root = export_dir.resolve()
    if not (resolved == export_root or export_root in resolved.parents):
        raise PermissionError(relative_path)
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(relative_path)
    return resolved, resolved.relative_to(export_root).as_posix()


def compact_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def truncate_text(
    text: str,
    *,
    char_limit: int = 24000,
    line_limit: int = 320,
) -> dict[str, Any]:
    original_lines = text.splitlines()
    preview = text
    truncated = False
    if len(preview) > char_limit:
        preview = preview[:char_limit]
        truncated = True
    preview_lines = preview.splitlines()
    if len(preview_lines) > line_limit:
        preview = "\n".join(preview_lines[:line_limit])
        truncated = True
    return {
        "text": preview,
        "truncated": truncated,
        "line_count": len(original_lines),
    }


def preview_csv(path: Path) -> dict[str, Any]:
    headers: list[str] = []
    rows: list[list[str]] = []
    total_rows = 0
    truncated = False

    with path.open("r", newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        headers = [str(value) for value in next(reader, [])][:12]
        for row in reader:
            total_rows += 1
            if len(rows) < 40:
                rows.append([str(value) for value in row[:12]])
            if len(row) > 12:
                truncated = True
        if total_rows > len(rows):
            truncated = True

    return {
        "kind": "table",
        "headers": headers,
        "rows": rows,
        "total_rows": total_rows,
        "preview_rows": len(rows),
        "truncated": truncated,
    }


def preview_jsonl(path: Path) -> dict[str, Any]:
    parsed_rows: list[dict[str, Any]] = []
    total_rows = 0
    truncated = False
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            total_rows += 1
            if len(parsed_rows) >= 40:
                truncated = True
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                truncated_text = truncate_text(path.read_text(encoding="utf-8", errors="replace"))
                return {
                    "kind": "text",
                    "text": truncated_text["text"],
                    "truncated": truncated_text["truncated"],
                    "line_count": truncated_text["line_count"],
                }
            if isinstance(payload, dict):
                parsed_rows.append(payload)
            else:
                parsed_rows.append({"value": payload})

    keys: list[str] = []
    for row in parsed_rows:
        for key in row.keys():
            if key not in keys:
                keys.append(key)
            if len(keys) >= 12:
                break
        if len(keys) >= 12:
            truncated = True
            break

    rows = [
        [compact_cell(row.get(key, "")) for key in keys]
        for row in parsed_rows
    ]

    return {
        "kind": "table",
        "headers": keys,
        "rows": rows,
        "total_rows": total_rows,
        "preview_rows": len(rows),
        "truncated": truncated or total_rows > len(rows),
    }


def preview_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    pretty = json.dumps(payload, ensure_ascii=False, indent=2)
    preview = truncate_text(pretty)
    return {
        "kind": "json",
        "text": preview["text"],
        "truncated": preview["truncated"],
        "line_count": preview["line_count"],
    }


def preview_text(path: Path, *, kind: str) -> dict[str, Any]:
    preview = truncate_text(path.read_text(encoding="utf-8", errors="replace"))
    return {
        "kind": kind,
        "text": preview["text"],
        "truncated": preview["truncated"],
        "line_count": preview["line_count"],
    }


def build_artifact_preview(export_dir: Path, relative_path: str) -> dict[str, Any]:
    resolved, normalized_path = resolve_export_path(export_dir, relative_path)
    group_key = artifact_group(normalized_path)
    kind_key = artifact_kind(resolved)
    stat = resolved.stat()
    artifact = {
        "name": resolved.name,
        "relative_path": normalized_path,
        "href": f"/exports/{normalized_path}",
        "group_key": group_key,
        "group_label": ARTIFACT_GROUPS[group_key],
        "kind_key": kind_key,
        "kind_label": ARTIFACT_KIND_LABELS[kind_key],
        "size_bytes": stat.st_size,
        "size_human": format_bytes(stat.st_size),
        "modified_at": datetime.fromtimestamp(stat.st_mtime)
        .astimezone()
        .isoformat(timespec="seconds"),
    }

    if kind_key == "csv":
        preview = preview_csv(resolved)
    elif kind_key == "jsonl":
        preview = preview_jsonl(resolved)
    elif kind_key == "json":
        preview = preview_json(resolved)
    elif kind_key == "html":
        preview = {
            "kind": "html",
            "url": artifact["href"],
        }
    elif kind_key == "markdown":
        preview = preview_text(resolved, kind="markdown")
    elif kind_key == "text":
        preview = preview_text(resolved, kind="text")
    else:
        preview = {"kind": "binary"}

    return {"artifact": artifact, "preview": preview}


def load_snapshot_bundle(config: dict[str, str]) -> dict[str, Any]:
    export_dir = Path(config["HH_EXPORT_DIR"])
    history_path = export_dir / "history" / "hh_export_runs.csv"
    snapshot_path = export_dir / "hh_snapshot.json"

    snapshot = read_json(
        snapshot_path,
        {
            "metrics": {
                "generated_at": "",
                "generated_at_human": "",
                "active_negotiations": 0,
                "distinct_employers": 0,
                "distinct_resumes": 0,
                "contacts_total": 0,
                "skipped_total": 0,
                "state_counts": {},
                "top_employers": [],
                "resume_counts": [],
            },
            "active_negotiations": [],
            "sqlite_stats": {
                "recent_skipped": [],
                "recent_contacts": [],
                "skipped_by_reason": [],
            },
        },
    )
    history_rows = read_csv_rows(history_path)
    return {
        "snapshot": snapshot,
        "history": history_rows,
        "downloads": build_downloads(export_dir),
        "artifacts": build_artifact_catalog(export_dir),
        "export_dir": str(export_dir),
    }


@dataclass
class JobRecord:
    job_id: str
    task: str
    label: str
    description: str
    status: str
    started_at: str
    finished_at: str | None
    exit_code: int | None
    pid: int | None
    log_path: str


class TaskRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, JobRecord] = {}
        self._history: list[JobRecord] = []

    def start(self, task: str, export_dir: Path) -> JobRecord:
        if task not in TASK_DEFS:
            raise KeyError(task)

        with self._lock:
            current = self._jobs.get(task)
            if current and current.status == "running":
                return current

            timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
            job_id = f"{timestamp}_{task}"
            jobs_dir = export_dir / "ui_jobs"
            jobs_dir.mkdir(parents=True, exist_ok=True)
            log_path = jobs_dir / f"{job_id}.log"
            log_handle = log_path.open("w", encoding="utf-8")
            process = subprocess.Popen(  # noqa: S603
                ["bash", str(TASK_DEFS[task]["script"])],
                cwd=str(REPO_DIR),
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            record = JobRecord(
                job_id=job_id,
                task=task,
                label=str(TASK_DEFS[task]["label"]),
                description=str(TASK_DEFS[task]["description"]),
                status="running",
                started_at=iso_now(),
                finished_at=None,
                exit_code=None,
                pid=process.pid,
                log_path=str(log_path),
            )
            self._jobs[task] = record
            self._history.append(record)

        watcher = threading.Thread(
            target=self._watch_process,
            args=(task, process, log_handle),
            daemon=True,
        )
        watcher.start()
        return record

    def _watch_process(
        self,
        task: str,
        process: subprocess.Popen[str],
        log_handle: Any,
    ) -> None:
        try:
            exit_code = process.wait()
        finally:
            log_handle.close()

        with self._lock:
            record = self._jobs.get(task)
            if not record:
                return
            record.exit_code = exit_code
            record.finished_at = iso_now()
            record.pid = None
            record.status = "success" if exit_code == 0 else "failed"

    def status(self) -> dict[str, Any]:
        with self._lock:
            by_task: dict[str, dict[str, Any]] = {}
            for task_name, task_def in TASK_DEFS.items():
                record = self._jobs.get(task_name)
                by_task[task_name] = {
                    "task": task_name,
                    "label": task_def["label"],
                    "description": task_def["description"],
                    "accent": task_def["accent"],
                    "running": bool(record and record.status == "running"),
                    "last_run": self._serialize_record(record),
                }

            history = [
                self._serialize_record(record)
                for record in reversed(self._history[-12:])
            ]
        return {"by_task": by_task, "history": history}

    def find_by_job_id(self, job_id: str) -> JobRecord | None:
        with self._lock:
            for record in reversed(self._history):
                if record.job_id == job_id:
                    return record
        return None

    @staticmethod
    def _serialize_record(record: JobRecord | None) -> dict[str, Any] | None:
        if record is None:
            return None
        return {
            "job_id": record.job_id,
            "task": record.task,
            "label": record.label,
            "description": record.description,
            "status": record.status,
            "started_at": record.started_at,
            "finished_at": record.finished_at,
            "exit_code": record.exit_code,
            "pid": record.pid,
            "log_path": record.log_path,
        }


RUNNER = TaskRunner()


class HHUIHandler(BaseHTTPRequestHandler):
    server_version = "HHUILocal/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/overview":
            self._send_json(self._build_overview())
            return

        if path == "/api/artifact":
            query = parse_qs(parsed.query)
            relative_path = query.get("path", [""])[0]
            payload = self._artifact_payload(relative_path)
            status = HTTPStatus.OK if "error" not in payload else HTTPStatus.NOT_FOUND
            if not relative_path:
                status = HTTPStatus.BAD_REQUEST
            self._send_json(payload, status=status)
            return

        if path.startswith("/api/job-log/"):
            job_id = path.rsplit("/", 1)[-1]
            self._send_json(self._job_log_payload(job_id))
            return

        if path == "/" or path == "/index.html":
            self._serve_file(UI_DIR / "index.html", "text/html; charset=utf-8")
            return

        if path.startswith("/assets/"):
            relative = path.removeprefix("/assets/")
            self._serve_static(UI_DIR / "assets" / relative)
            return

        if path.startswith("/exports/"):
            relative = path.removeprefix("/exports/")
            self._serve_static(
                Path(load_shell_config()["HH_EXPORT_DIR"]) / relative,
                extra_roots=[Path(load_shell_config()["HH_EXPORT_DIR"])],
            )
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_HEAD(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/" or path == "/index.html":
            self._send_head(UI_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path.startswith("/assets/"):
            relative = path.removeprefix("/assets/")
            self._send_head(
                UI_DIR / "assets" / relative,
                self._guess_content_type(Path(relative)),
            )
            return
        if path.startswith("/exports/"):
            relative = path.removeprefix("/exports/")
            export_dir = Path(load_shell_config()["HH_EXPORT_DIR"])
            self._send_head(
                export_dir / relative,
                self._guess_content_type(Path(relative)),
                extra_roots=[export_dir],
            )
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/run/"):
            task = path.rsplit("/", 1)[-1]
            self._handle_run(task)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def _handle_run(self, task: str) -> None:
        config = load_shell_config()
        export_dir = Path(config["HH_EXPORT_DIR"])
        try:
            record = RUNNER.start(task, export_dir)
        except KeyError:
            self._send_json({"error": "unknown task"}, status=HTTPStatus.NOT_FOUND)
            return
        except OSError as exc:
            self._send_json(
                {"error": f"failed to start task: {exc}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return

        self._send_json(
            {
                "ok": True,
                "task": task,
                "record": RUNNER._serialize_record(record),
            },
            status=HTTPStatus.ACCEPTED,
        )

    def _build_overview(self) -> dict[str, Any]:
        config = load_shell_config()
        export_dir = Path(config["HH_EXPORT_DIR"])
        bundle = load_snapshot_bundle(config)
        jobs = RUNNER.status()
        hh_log_path = Path(config["HH_LOG"])
        launchd_log_path = Path.home() / "hh.launchd.log"

        return {
            "generated_at": iso_now(),
            "config": {
                "search": config.get("HH_SEARCH", ""),
                "reply_only_invitations": config.get("HH_REPLY_ONLY_INVITATIONS", "1")
                == "1",
                "export_dir": str(export_dir),
                "config_dir": config.get("HH_CONFIG_DIR", ""),
                "ui_url": (
                    f"http://{config.get('HH_UI_HOST', '127.0.0.1')}:"
                    f"{config.get('HH_UI_PORT', '8765')}"
                ),
            },
            "snapshot": bundle["snapshot"],
            "history": bundle["history"],
            "downloads": bundle["downloads"],
            "artifacts": bundle["artifacts"],
            "jobs": jobs,
            "launchd": load_launchd_status(),
            "logs": {
                "hh": {
                    "path": str(hh_log_path),
                    "lines": read_tail(hh_log_path),
                },
                "launchd": {
                    "path": str(launchd_log_path),
                    "lines": read_tail(launchd_log_path),
                },
            },
        }

    def _job_log_payload(self, job_id: str) -> dict[str, Any]:
        record = RUNNER.find_by_job_id(job_id)
        if record:
            log_path = Path(record.log_path)
            return {
                "job_id": job_id,
                "log_path": str(log_path),
                "lines": read_tail(log_path, limit=200),
            }
        return {"job_id": job_id, "lines": []}

    def _artifact_payload(self, relative_path: str) -> dict[str, Any]:
        if not relative_path:
            return {"error": "path is required"}

        export_dir = Path(load_shell_config()["HH_EXPORT_DIR"])
        try:
            return build_artifact_preview(export_dir, relative_path)
        except FileNotFoundError:
            return {"error": "artifact not found"}
        except PermissionError:
            return {"error": "artifact path is forbidden"}
        except (json.JSONDecodeError, UnicodeDecodeError, csv.Error) as exc:
            return {"error": f"failed to build preview: {exc}"}

    def _serve_static(self, path: Path, *, extra_roots: list[Path] | None = None) -> None:
        resolved = path.resolve()
        allowed_roots = [UI_DIR.resolve(), REPO_DIR.resolve()]
        if extra_roots:
            allowed_roots.extend(root.resolve() for root in extra_roots)
        if not any(root == resolved or root in resolved.parents for root in allowed_roots):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        self._serve_file(resolved, self._guess_content_type(resolved))

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if content_type.startswith("application/json"):
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_head(
        self,
        path: Path,
        content_type: str,
        *,
        extra_roots: list[Path] | None = None,
    ) -> None:
        resolved = path.resolve()
        allowed_roots = [UI_DIR.resolve(), REPO_DIR.resolve()]
        if extra_roots:
            allowed_roots.extend(root.resolve() for root in extra_roots)
        if not any(root == resolved or root in resolved.parents for root in allowed_roots):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not resolved.exists() or not resolved.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(resolved.stat().st_size))
        self.end_headers()

    def _send_json(self, payload: Any, *, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def _guess_content_type(path: Path) -> str:
        if path.suffix == ".css":
            return "text/css; charset=utf-8"
        if path.suffix == ".js":
            return "application/javascript; charset=utf-8"
        if path.suffix == ".json":
            return "application/json; charset=utf-8"
        if path.suffix == ".jsonl":
            return "application/x-ndjson; charset=utf-8"
        if path.suffix == ".csv":
            return "text/csv; charset=utf-8"
        if path.suffix == ".md":
            return "text/markdown; charset=utf-8"
        if path.suffix == ".html":
            return "text/html; charset=utf-8"
        if path.suffix in {".log", ".txt"}:
            return "text/plain; charset=utf-8"
        return "application/octet-stream"


def main() -> int:
    args = parse_args()
    config = load_shell_config()
    host = args.host or os.environ.get("HH_UI_HOST", config.get("HH_UI_HOST", "127.0.0.1"))
    port = args.port or int(os.environ.get("HH_UI_PORT", config.get("HH_UI_PORT", "8765")))
    server = ThreadingHTTPServer((host, port), HHUIHandler)
    print(f"HH UI listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
