from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from helpers import load_script_module


ui = load_script_module("serve_hh_ui", "scripts/serve_hh_ui.py")


class ServeHHUITests(unittest.TestCase):
    def test_artifact_classification_and_formatting(self) -> None:
        self.assertEqual(ui.format_bytes(512), "512 B")
        self.assertEqual(ui.format_bytes(2048), "2.0 KB")
        self.assertEqual(ui.artifact_group("history/run.csv"), "history")
        self.assertEqual(ui.artifact_group("ui_jobs/job.log"), "jobs")
        self.assertEqual(ui.artifact_group("hh_snapshot.json"), "current")
        self.assertEqual(ui.artifact_kind(Path("x.csv")), "csv")
        self.assertEqual(ui.artifact_kind(Path("x.md")), "markdown")
        self.assertEqual(ui.artifact_kind(Path("x.bin")), "binary")

    def test_resolve_export_path_blocks_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp) / "exports"
            export_dir.mkdir()
            safe = export_dir / "safe.txt"
            safe.write_text("ok", encoding="utf-8")
            outside = Path(tmp) / "outside.txt"
            outside.write_text("no", encoding="utf-8")

            resolved, relative = ui.resolve_export_path(export_dir, "safe.txt")
            self.assertEqual(resolved, safe.resolve())
            self.assertEqual(relative, "safe.txt")
            with self.assertRaises(PermissionError):
                ui.resolve_export_path(export_dir, "../outside.txt")

    def test_build_artifact_catalog_and_previews(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = Path(tmp)
            (export_dir / "history").mkdir()
            (export_dir / "ui_jobs").mkdir()
            (export_dir / "hh_state_counts.csv").write_text("state,total\nresponse,2\n", encoding="utf-8")
            (export_dir / "hh_snapshot.json").write_text('{"metrics":{"active":2}}\n', encoding="utf-8")
            (export_dir / "history" / "hh_export_runs.jsonl").write_text('{"run":1}\n{"run":2}\n', encoding="utf-8")
            (export_dir / "ui_jobs" / "job.log").write_text("done\n", encoding="utf-8")
            (export_dir / "index.html").write_text("<html></html>", encoding="utf-8")

            catalog = ui.build_artifact_catalog(export_dir)
            self.assertEqual(catalog["summary"]["total_files"], 5)
            self.assertIn("current", {group["key"] for group in catalog["summary"]["groups"]})
            self.assertIn("history", {group["key"] for group in catalog["summary"]["groups"]})

            csv_preview = ui.build_artifact_preview(export_dir, "hh_state_counts.csv")
            self.assertEqual(csv_preview["preview"]["kind"], "table")
            self.assertEqual(csv_preview["preview"]["headers"], ["state", "total"])

            json_preview = ui.build_artifact_preview(export_dir, "hh_snapshot.json")
            self.assertEqual(json_preview["preview"]["kind"], "json")

            jsonl_preview = ui.build_artifact_preview(export_dir, "history/hh_export_runs.jsonl")
            self.assertEqual(jsonl_preview["preview"]["kind"], "table")
            self.assertEqual(jsonl_preview["preview"]["total_rows"], 2)

            html_preview = ui.build_artifact_preview(export_dir, "index.html")
            self.assertEqual(html_preview["preview"], {"kind": "html", "url": "/exports/index.html"})

    def test_load_snapshot_bundle_uses_empty_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = ui.load_snapshot_bundle({"HH_EXPORT_DIR": tmp})
            self.assertEqual(bundle["snapshot"]["metrics"]["active_negotiations"], 0)
            self.assertEqual(bundle["downloads"], [])
            self.assertEqual(bundle["artifacts"]["summary"]["total_files"], 0)

    def test_json_preview_rejects_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                ui.preview_json(path)


if __name__ == "__main__":
    unittest.main()
