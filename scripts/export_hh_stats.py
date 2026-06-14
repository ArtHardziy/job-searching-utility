#!/usr/bin/env python3
"""Export HH negotiations stats into repo-local files."""

from __future__ import annotations

import argparse
import csv
import html
import json
import sqlite3
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export negotiations and skipped-vacancy stats."
    )
    parser.add_argument("--hh-bin", required=True)
    parser.add_argument("--config-dir", required=True)
    parser.add_argument("--export-dir", required=True)
    parser.add_argument("--max-pages", type=int, default=25)
    return parser.parse_args()


def run_hh_json(hh_bin: str, config_dir: str, *args: str) -> Any:
    cmd = [hh_bin, "-c", config_dir, *args]
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        if not details:
            details = f"command exited with status {exc.returncode}"
        raise RuntimeError(
            "hh-applicant-tool failed while exporting stats: " + details
        ) from exc
    return json.loads(result.stdout)


def fetch_negotiations(
    hh_bin: str,
    config_dir: str,
    max_pages: int,
) -> list[dict[str, Any]]:
    negotiations: list[dict[str, Any]] = []
    for page in range(max_pages):
        payload = run_hh_json(
            hh_bin,
            config_dir,
            "call-api",
            "/negotiations",
            "status=active",
            "per_page=100",
            f"page={page}",
        )
        items = payload.get("items") or []
        if not items:
            break
        negotiations.extend(items)
        if page + 1 >= int(payload.get("pages") or 0):
            break
    return negotiations


def parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def read_sqlite_stats(db_path: Path) -> dict[str, Any]:
    if not db_path.exists():
        return {
            "skipped_total": 0,
            "contacts_total": 0,
            "skipped_by_reason": [],
            "recent_skipped": [],
            "recent_contacts": [],
        }

    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row

        skipped_total = conn.execute(
            "SELECT COUNT(*) AS total FROM skipped_vacancies"
        ).fetchone()["total"]
        contacts_total = conn.execute(
            "SELECT COUNT(*) AS total FROM vacancy_contacts"
        ).fetchone()["total"]

        skipped_by_reason = conn.execute(
            """
            SELECT reason, COUNT(*) AS total
            FROM skipped_vacancies
            GROUP BY reason
            ORDER BY total DESC, reason
            """
        ).fetchall()

        recent_skipped = conn.execute(
            """
            SELECT created_at, employer_name, name, reason, alternate_url
            FROM skipped_vacancies
            ORDER BY created_at DESC
            LIMIT 20
            """
        ).fetchall()

        recent_contacts = conn.execute(
            """
            SELECT updated_at, employer_name, vacancy_name, email, phone_numbers
            FROM vacancy_contacts
            ORDER BY updated_at DESC
            LIMIT 20
            """
        ).fetchall()

        return {
            "skipped_total": int(skipped_total or 0),
            "contacts_total": int(contacts_total or 0),
            "skipped_by_reason": [dict(row) for row in skipped_by_reason],
            "recent_skipped": [dict(row) for row in recent_skipped],
            "recent_contacts": [dict(row) for row in recent_contacts],
        }
    finally:
        conn.close()


def build_rows(negotiations: list[dict[str, Any]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in negotiations:
        vacancy = item.get("vacancy") or {}
        employer = vacancy.get("employer") or {}
        resume = item.get("resume") or {}
        row = {
            "negotiation_id": str(item.get("id") or ""),
            "state": str((item.get("state") or {}).get("id") or ""),
            "updated_at": str(item.get("updated_at") or ""),
            "created_at": str(item.get("created_at") or ""),
            "vacancy_id": str(vacancy.get("id") or ""),
            "vacancy_name": str(vacancy.get("name") or ""),
            "vacancy_url": str(vacancy.get("alternate_url") or ""),
            "employer_id": str(employer.get("id") or ""),
            "employer_name": str(employer.get("name") or ""),
            "resume_id": str(resume.get("id") or ""),
            "resume_title": str(resume.get("title") or ""),
        }
        rows.append(row)
    rows.sort(key=lambda row: parse_dt(row["updated_at"]), reverse=True)
    return rows


def build_metrics(
    generated_at: datetime,
    rows: list[dict[str, str]],
    sqlite_stats: dict[str, Any],
) -> dict[str, Any]:
    state_counts = Counter(row["state"] for row in rows if row["state"])
    employer_counts = Counter(
        row["employer_name"] for row in rows if row["employer_name"]
    )
    resume_counts = Counter(
        (row["resume_title"], row["resume_id"])
        for row in rows
        if row["resume_title"] or row["resume_id"]
    )

    return {
        "generated_at": generated_at.isoformat(timespec="seconds"),
        "generated_at_human": generated_at.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "snapshot_id": generated_at.strftime("%Y%m%d_%H%M%S"),
        "active_negotiations": len(rows),
        "distinct_employers": len(employer_counts),
        "distinct_resumes": len(resume_counts),
        "latest_negotiation_updated_at": rows[0]["updated_at"] if rows else "",
        "skipped_total": int(sqlite_stats.get("skipped_total") or 0),
        "contacts_total": int(sqlite_stats.get("contacts_total") or 0),
        "state_counts": dict(state_counts),
        "top_employers": [
            {"employer_name": employer, "total": total}
            for employer, total in employer_counts.most_common()
        ],
        "resume_counts": [
            {"resume_title": title, "resume_id": resume_id, "total": total}
            for (title, resume_id), total in resume_counts.most_common()
        ],
    }


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_markdown_summary(
    path: Path,
    rows: list[dict[str, str]],
    sqlite_stats: dict[str, Any],
    metrics: dict[str, Any],
) -> None:
    state_counts = metrics["state_counts"]
    top_employers = metrics["top_employers"]
    resume_counts = metrics["resume_counts"]

    lines = [
        "# HH stats",
        "",
        f"- Updated at: {metrics['generated_at_human']}",
        f"- Active negotiations: {metrics['active_negotiations']}",
        f"- Distinct employers: {metrics['distinct_employers']}",
        f"- Distinct resumes: {metrics['distinct_resumes']}",
        f"- Contacts in local DB: {metrics['contacts_total']}",
        f"- Skipped vacancies in local DB: {metrics['skipped_total']}",
        "",
        "## By state",
        "",
    ]

    if state_counts:
        for state, total in sorted(
            state_counts.items(),
            key=lambda item: (-item[1], item[0]),
        ):
            lines.append(f"- `{state}`: {total}")
    else:
        lines.append("- No active negotiations found.")

    lines.extend(["", "## Top employers", ""])
    if top_employers:
        for row in top_employers[:15]:
            lines.append(f"- {row['employer_name']}: {row['total']}")
    else:
        lines.append("- No employer data.")

    lines.extend(["", "## By resume", ""])
    if resume_counts:
        for row in resume_counts:
            title = row["resume_title"] or "Untitled resume"
            resume_id = row["resume_id"] or "no-id"
            lines.append(f"- {title} (`{resume_id}`): {row['total']}")
    else:
        lines.append("- No resume data.")

    lines.extend(["", "## Recent negotiations", ""])
    if rows:
        for row in rows[:20]:
            lines.append(
                f"- {row['updated_at']} | `{row['state']}` | {row['employer_name']} | "
                f"{row['vacancy_name']} | {row['vacancy_url']}"
            )
    else:
        lines.append("- No negotiations.")

    lines.extend(["", "## Skipped by reason", ""])
    skipped_by_reason = sqlite_stats.get("skipped_by_reason") or []
    if skipped_by_reason:
        for row in skipped_by_reason:
            lines.append(f"- `{row['reason']}`: {row['total']}")
    else:
        lines.append("- No skipped vacancies in local DB.")

    lines.extend(["", "## Recent skipped vacancies", ""])
    recent_skipped = sqlite_stats.get("recent_skipped") or []
    if recent_skipped:
        for row in recent_skipped[:10]:
            lines.append(
                f"- {row['created_at']} | {row['employer_name']} | {row['name']} | "
                f"`{row['reason']}` | {row['alternate_url'] or ''}"
            )
    else:
        lines.append("- No recent skipped vacancies.")

    lines.extend(["", "## Recent contacts", ""])
    recent_contacts = sqlite_stats.get("recent_contacts") or []
    if recent_contacts:
        for row in recent_contacts[:10]:
            lines.append(
                f"- {row['updated_at']} | {row['employer_name']} | {row['vacancy_name']} | "
                f"{row['email'] or 'no email'}"
            )
    else:
        lines.append("- No vacancy contacts in local DB.")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_table(
    headers: list[str],
    rows: list[list[str]],
    *,
    empty_message: str,
) -> str:
    if not rows:
        return f'<p class="empty">{html.escape(empty_message)}</p>'

    head_html = "".join(f"<th>{html.escape(header)}</th>" for header in headers)
    body_html = []
    for row in rows:
        cells = "".join(f"<td>{cell}</td>" for cell in row)
        body_html.append(f"<tr>{cells}</tr>")
    return (
        '<div class="table-wrap"><table><thead><tr>'
        f"{head_html}</tr></thead><tbody>{''.join(body_html)}</tbody></table></div>"
    )


def link_or_dash(label: str, url: str) -> str:
    if not url:
        return html.escape(label or "—")
    escaped_label = html.escape(label or url)
    escaped_url = html.escape(url, quote=True)
    return f'<a href="{escaped_url}" target="_blank" rel="noreferrer">{escaped_label}</a>'


def write_dashboard(
    path: Path,
    metrics: dict[str, Any],
    rows: list[dict[str, str]],
    sqlite_stats: dict[str, Any],
    history_rows: list[dict[str, str]],
) -> None:
    state_rows = [
        [f"<code>{html.escape(state)}</code>", str(total)]
        for state, total in sorted(
            metrics["state_counts"].items(),
            key=lambda item: (-item[1], item[0]),
        )
    ]
    employer_rows = [
        [html.escape(row["employer_name"] or "—"), str(row["total"])]
        for row in metrics["top_employers"][:20]
    ]
    resume_rows = [
        [
            html.escape(row["resume_title"] or "Untitled resume"),
            f"<code>{html.escape(row['resume_id'] or 'no-id')}</code>",
            str(row["total"]),
        ]
        for row in metrics["resume_counts"]
    ]
    negotiations_rows = [
        [
            html.escape(row["updated_at"]),
            f"<code>{html.escape(row['state'] or '—')}</code>",
            html.escape(row["employer_name"] or "—"),
            link_or_dash(row["vacancy_name"] or "—", row["vacancy_url"]),
            f"<code>{html.escape(row['resume_title'] or row['resume_id'] or '—')}</code>",
        ]
        for row in rows[:50]
    ]
    skipped_rows = [
        [
            html.escape(str(row["created_at"] or "")),
            html.escape(str(row["employer_name"] or "—")),
            link_or_dash(
                str(row["name"] or "—"),
                str(row["alternate_url"] or ""),
            ),
            f"<code>{html.escape(str(row['reason'] or '—'))}</code>",
        ]
        for row in (sqlite_stats.get("recent_skipped") or [])[:20]
    ]
    contact_rows = [
        [
            html.escape(str(row["updated_at"] or "")),
            html.escape(str(row["employer_name"] or "—")),
            html.escape(str(row["vacancy_name"] or "—")),
            html.escape(str(row["email"] or "no email")),
        ]
        for row in (sqlite_stats.get("recent_contacts") or [])[:20]
    ]
    history_table_rows = [
        [
            html.escape(row["generated_at"]),
            str(row["active_negotiations"]),
            str(row["distinct_employers"]),
            str(row["distinct_resumes"]),
            str(row["contacts_total"]),
            str(row["skipped_total"]),
            f"<code>{html.escape(row['top_state'] or '—')}</code>",
            html.escape(row["top_employer"] or "—"),
        ]
        for row in reversed(history_rows[-20:])
    ]

    html_text = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HH Stats Dashboard</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f4efe8;
      --surface: #fffdf9;
      --surface-2: #f8f3ec;
      --text: #1e1b18;
      --muted: #6a6259;
      --accent: #b85c38;
      --accent-soft: #f0d8cc;
      --border: #dfd3c6;
      --shadow: 0 12px 30px rgba(47, 35, 20, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "SF Pro Text", "Segoe UI", sans-serif;
      background:
        radial-gradient(circle at top right, rgba(184, 92, 56, 0.12), transparent 24rem),
        linear-gradient(180deg, #fbf7f1 0%, var(--bg) 100%);
      color: var(--text);
    }}
    a {{ color: var(--accent); }}
    code {{
      font-family: "SF Mono", "Menlo", monospace;
      background: var(--surface-2);
      padding: 0.1rem 0.35rem;
      border-radius: 0.35rem;
    }}
    .page {{
      max-width: 1400px;
      margin: 0 auto;
      padding: 32px 20px 48px;
    }}
    .hero {{
      background: rgba(255, 253, 249, 0.88);
      backdrop-filter: blur(10px);
      border: 1px solid rgba(223, 211, 198, 0.8);
      box-shadow: var(--shadow);
      border-radius: 24px;
      padding: 28px;
      margin-bottom: 20px;
    }}
    .hero h1 {{
      margin: 0 0 8px;
      font-size: clamp(2rem, 4vw, 3.4rem);
      line-height: 1;
      letter-spacing: -0.04em;
    }}
    .hero p {{
      margin: 0;
      color: var(--muted);
      max-width: 70ch;
    }}
    .links {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 18px;
    }}
    .links a {{
      text-decoration: none;
      color: var(--text);
      border: 1px solid var(--border);
      background: var(--surface);
      padding: 10px 14px;
      border-radius: 999px;
    }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 18px;
      box-shadow: var(--shadow);
    }}
    .card .label {{
      color: var(--muted);
      font-size: 0.92rem;
      margin-bottom: 8px;
    }}
    .card .value {{
      font-size: clamp(1.8rem, 4vw, 2.6rem);
      line-height: 1;
      font-weight: 700;
      letter-spacing: -0.04em;
    }}
    .sections {{
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 16px;
    }}
    .panel {{
      grid-column: span 12;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 22px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }}
    .panel.compact {{
      grid-column: span 6;
    }}
    .panel header {{
      padding: 18px 20px 8px;
    }}
    .panel h2 {{
      margin: 0;
      font-size: 1.2rem;
    }}
    .panel p {{
      margin: 6px 0 0;
      color: var(--muted);
    }}
    .table-wrap {{
      overflow-x: auto;
      padding: 0 10px 14px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 520px;
    }}
    th, td {{
      padding: 12px 10px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
    }}
    tbody tr:hover {{
      background: rgba(240, 216, 204, 0.22);
    }}
    .empty {{
      color: var(--muted);
      padding: 0 20px 18px;
    }}
    @media (max-width: 1000px) {{
      .panel.compact {{
        grid-column: span 12;
      }}
    }}
  </style>
</head>
<body>
  <main class="page">
    <section class="hero">
      <h1>HH automation stats</h1>
      <p>Актуальный снимок по активным откликам, контактам, пропускам и истории запусков. Обновлено: {html.escape(metrics['generated_at_human'])}.</p>
      <div class="links">
        <a href="./hh_active_negotiations.csv">Активные отклики CSV</a>
        <a href="./hh_active_negotiations.json">Активные отклики JSON</a>
        <a href="./hh_snapshot.json">Полный snapshot JSON</a>
        <a href="./hh_stats_summary.md">Markdown summary</a>
        <a href="./hh_state_counts.csv">Статусы CSV</a>
        <a href="./hh_employer_counts.csv">Работодатели CSV</a>
        <a href="./hh_resume_counts.csv">Резюме CSV</a>
        <a href="./hh_skipped_by_reason.csv">Причины пропусков CSV</a>
        <a href="./history/hh_export_runs.csv">История запусков CSV</a>
      </div>
    </section>

    <section class="cards">
      <article class="card">
        <div class="label">Активные отклики</div>
        <div class="value">{metrics['active_negotiations']}</div>
      </article>
      <article class="card">
        <div class="label">Работодатели</div>
        <div class="value">{metrics['distinct_employers']}</div>
      </article>
      <article class="card">
        <div class="label">Резюме</div>
        <div class="value">{metrics['distinct_resumes']}</div>
      </article>
      <article class="card">
        <div class="label">Контакты в БД</div>
        <div class="value">{metrics['contacts_total']}</div>
      </article>
      <article class="card">
        <div class="label">Пропуски в БД</div>
        <div class="value">{metrics['skipped_total']}</div>
      </article>
    </section>

    <section class="sections">
      <article class="panel compact">
        <header>
          <h2>По статусам</h2>
          <p>Текущая раскладка активных переговоров.</p>
        </header>
        {render_table(["Статус", "Количество"], state_rows, empty_message="Нет активных откликов.")}
      </article>

      <article class="panel compact">
        <header>
          <h2>Топ работодателей</h2>
          <p>Где сейчас больше всего активных откликов.</p>
        </header>
        {render_table(["Работодатель", "Количество"], employer_rows, empty_message="Нет данных по работодателям.")}
      </article>

      <article class="panel compact">
        <header>
          <h2>По резюме</h2>
          <p>На какие версии резюме висят активные отклики.</p>
        </header>
        {render_table(["Резюме", "Resume ID", "Количество"], resume_rows, empty_message="Нет данных по резюме.")}
      </article>

      <article class="panel compact">
        <header>
          <h2>История запусков</h2>
          <p>Последние 20 экспортов для динамики по дням.</p>
        </header>
        {render_table(
            ["Время", "Активные", "Работодатели", "Резюме", "Контакты", "Пропуски", "Топ-статус", "Топ-работодатель"],
            history_table_rows,
            empty_message="История запусков пока пуста.",
        )}
      </article>

      <article class="panel">
        <header>
          <h2>Последние активные отклики</h2>
          <p>Первые 50 записей, отсортированных по времени обновления.</p>
        </header>
        {render_table(
            ["Обновлено", "Статус", "Работодатель", "Вакансия", "Резюме"],
            negotiations_rows,
            empty_message="Нет активных откликов.",
        )}
      </article>

      <article class="panel compact">
        <header>
          <h2>Недавние пропуски</h2>
          <p>Что инструмент отсеял и почему.</p>
        </header>
        {render_table(
            ["Создано", "Работодатель", "Вакансия", "Причина"],
            skipped_rows,
            empty_message="Нет данных по пропущенным вакансиям.",
        )}
      </article>

      <article class="panel compact">
        <header>
          <h2>Недавние контакты</h2>
          <p>Контакты, собранные из вакансий и переговоров.</p>
        </header>
        {render_table(
            ["Обновлено", "Работодатель", "Вакансия", "Email"],
            contact_rows,
            empty_message="Нет сохранённых контактов.",
        )}
      </article>
    </section>
  </main>
</body>
</html>
"""
    path.write_text(html_text, encoding="utf-8")


def read_history_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def append_history_row(path: Path, row: dict[str, Any]) -> list[dict[str, str]]:
    fieldnames = [
        "generated_at",
        "snapshot_id",
        "active_negotiations",
        "distinct_employers",
        "distinct_resumes",
        "contacts_total",
        "skipped_total",
        "latest_negotiation_updated_at",
        "top_state",
        "top_employer",
        "state_counts_json",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)
    return read_history_rows(path)


def append_history_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def build_count_rows(
    metrics: dict[str, Any],
    sqlite_stats: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    return {
        "state_counts": [
            {"state": state, "total": total}
            for state, total in sorted(
                metrics["state_counts"].items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
        "employer_counts": metrics["top_employers"],
        "resume_counts": metrics["resume_counts"],
        "skipped_by_reason": sqlite_stats.get("skipped_by_reason") or [],
    }


def main() -> int:
    args = parse_args()
    export_dir = Path(args.export_dir)
    history_dir = export_dir / "history"
    export_dir.mkdir(parents=True, exist_ok=True)
    history_dir.mkdir(parents=True, exist_ok=True)

    negotiations = fetch_negotiations(
        hh_bin=args.hh_bin,
        config_dir=args.config_dir,
        max_pages=args.max_pages,
    )
    rows = build_rows(negotiations)

    db_path = Path(args.config_dir) / "data"
    sqlite_stats = read_sqlite_stats(db_path)

    generated_at = datetime.now().astimezone()
    metrics = build_metrics(generated_at, rows, sqlite_stats)
    count_rows = build_count_rows(metrics, sqlite_stats)

    active_fieldnames = [
        "negotiation_id",
        "state",
        "updated_at",
        "created_at",
        "vacancy_id",
        "vacancy_name",
        "vacancy_url",
        "employer_id",
        "employer_name",
        "resume_id",
        "resume_title",
    ]

    write_csv(export_dir / "hh_active_negotiations.csv", rows, active_fieldnames)
    write_json(export_dir / "hh_active_negotiations.json", rows)
    write_csv(
        export_dir / "hh_state_counts.csv",
        count_rows["state_counts"],
        ["state", "total"],
    )
    write_csv(
        export_dir / "hh_employer_counts.csv",
        count_rows["employer_counts"],
        ["employer_name", "total"],
    )
    write_csv(
        export_dir / "hh_resume_counts.csv",
        count_rows["resume_counts"],
        ["resume_title", "resume_id", "total"],
    )
    write_csv(
        export_dir / "hh_skipped_by_reason.csv",
        count_rows["skipped_by_reason"],
        ["reason", "total"],
    )
    write_markdown_summary(
        export_dir / "hh_stats_summary.md",
        rows,
        sqlite_stats,
        metrics,
    )

    snapshot = {
        "metrics": metrics,
        "active_negotiations": rows,
        "sqlite_stats": sqlite_stats,
    }
    write_json(export_dir / "hh_snapshot.json", snapshot)

    history_row = {
        "generated_at": metrics["generated_at"],
        "snapshot_id": metrics["snapshot_id"],
        "active_negotiations": metrics["active_negotiations"],
        "distinct_employers": metrics["distinct_employers"],
        "distinct_resumes": metrics["distinct_resumes"],
        "contacts_total": metrics["contacts_total"],
        "skipped_total": metrics["skipped_total"],
        "latest_negotiation_updated_at": metrics["latest_negotiation_updated_at"],
        "top_state": max(
            metrics["state_counts"].items(),
            key=lambda item: item[1],
        )[0]
        if metrics["state_counts"]
        else "",
        "top_employer": metrics["top_employers"][0]["employer_name"]
        if metrics["top_employers"]
        else "",
        "state_counts_json": json.dumps(
            metrics["state_counts"],
            ensure_ascii=False,
            sort_keys=True,
        ),
    }

    history_rows = append_history_row(history_dir / "hh_export_runs.csv", history_row)
    append_history_jsonl(history_dir / "hh_export_runs.jsonl", history_row)

    snapshot_prefix = history_dir / metrics["snapshot_id"]
    write_json(snapshot_prefix.with_name(f"{metrics['snapshot_id']}_hh_snapshot.json"), snapshot)
    write_csv(
        snapshot_prefix.with_name(
            f"{metrics['snapshot_id']}_hh_active_negotiations.csv"
        ),
        rows,
        active_fieldnames,
    )

    dashboard_path = export_dir / "hh_dashboard.html"
    write_dashboard(
        dashboard_path,
        metrics,
        rows,
        sqlite_stats,
        history_rows,
    )
    write_dashboard(
        export_dir / "index.html",
        metrics,
        rows,
        sqlite_stats,
        history_rows,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
