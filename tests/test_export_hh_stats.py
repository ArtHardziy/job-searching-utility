from __future__ import annotations

import csv
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from helpers import load_script_module


export_stats = load_script_module("export_hh_stats", "scripts/export_hh_stats.py")


class ExportStatsTests(unittest.TestCase):
    def test_build_rows_flattens_and_sorts_negotiations(self) -> None:
        rows = export_stats.build_rows(
            [
                {
                    "id": "old",
                    "state": {"id": "response"},
                    "updated_at": "2026-06-12T10:00:00+0300",
                    "created_at": "2026-06-12T09:00:00+0300",
                    "vacancy": {
                        "id": "v1",
                        "name": "Backend",
                        "alternate_url": "https://example.test/v1",
                        "employer": {"id": "e1", "name": "Employer A"},
                    },
                    "resume": {"id": "r1", "title": "Main resume"},
                },
                {
                    "id": "new",
                    "state": {"id": "invitation"},
                    "updated_at": "2026-06-13T10:00:00+0300",
                    "created_at": "2026-06-13T09:00:00+0300",
                    "vacancy": {
                        "id": "v2",
                        "name": "Kotlin",
                        "alternate_url": "https://example.test/v2",
                        "employer": {"id": "e2", "name": "Employer B"},
                    },
                    "resume": {"id": "r1", "title": "Main resume"},
                },
            ]
        )

        self.assertEqual([row["negotiation_id"] for row in rows], ["new", "old"])
        self.assertEqual(rows[0]["state"], "invitation")
        self.assertEqual(rows[0]["employer_name"], "Employer B")
        self.assertEqual(rows[0]["resume_title"], "Main resume")

    def test_build_metrics_counts_pipeline_dimensions(self) -> None:
        rows = [
            {"state": "response", "employer_name": "A", "resume_title": "R", "resume_id": "1", "updated_at": "2026-06-13T10:00:00+00:00"},
            {"state": "response", "employer_name": "A", "resume_title": "R", "resume_id": "1", "updated_at": "2026-06-13T09:00:00+00:00"},
            {"state": "discard", "employer_name": "B", "resume_title": "Alt", "resume_id": "2", "updated_at": "2026-06-13T08:00:00+00:00"},
        ]
        metrics = export_stats.build_metrics(
            datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            rows,
            {"skipped_total": 5, "contacts_total": 3},
        )

        self.assertEqual(metrics["active_negotiations"], 3)
        self.assertEqual(metrics["distinct_employers"], 2)
        self.assertEqual(metrics["distinct_resumes"], 2)
        self.assertEqual(metrics["state_counts"], {"response": 2, "discard": 1})
        self.assertEqual(metrics["top_employers"][0], {"employer_name": "A", "total": 2})
        self.assertEqual(metrics["skipped_total"], 5)
        self.assertEqual(metrics["contacts_total"], 3)

    def test_read_sqlite_stats_handles_missing_and_existing_db(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = export_stats.read_sqlite_stats(Path(tmp) / "missing.sqlite")
            self.assertEqual(missing["skipped_total"], 0)
            self.assertEqual(missing["contacts_total"], 0)

            db_path = Path(tmp) / "data.sqlite"
            conn = sqlite3.connect(db_path)
            try:
                conn.executescript(
                    """
                    CREATE TABLE skipped_vacancies (
                      created_at TEXT,
                      employer_name TEXT,
                      name TEXT,
                      reason TEXT,
                      alternate_url TEXT
                    );
                    CREATE TABLE vacancy_contacts (
                      updated_at TEXT,
                      employer_name TEXT,
                      vacancy_name TEXT,
                      email TEXT,
                      phone_numbers TEXT
                    );
                    INSERT INTO skipped_vacancies VALUES
                      ('2026-06-13', 'A', 'Backend', 'excluded', 'https://example.test');
                    INSERT INTO vacancy_contacts VALUES
                      ('2026-06-13', 'A', 'Backend', 'hr at example.test', '');
                    """
                )
                conn.commit()
            finally:
                conn.close()

            stats = export_stats.read_sqlite_stats(db_path)
            self.assertEqual(stats["skipped_total"], 1)
            self.assertEqual(stats["contacts_total"], 1)
            self.assertEqual(stats["skipped_by_reason"][0]["reason"], "excluded")

    def test_write_csv_and_json_create_utf8_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "rows.csv"
            json_path = Path(tmp) / "payload.json"

            export_stats.write_csv(csv_path, [{"name": "Тест", "total": 1}], ["name", "total"])
            export_stats.write_json(json_path, {"name": "Тест"})

            with csv_path.open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows, [{"name": "Тест", "total": "1"}])
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), {"name": "Тест"})


if __name__ == "__main__":
    unittest.main()
