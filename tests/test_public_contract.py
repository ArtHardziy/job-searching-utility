from __future__ import annotations

import os
import re
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from helpers import REPO_DIR, run_git


PRIVATE_PATH_PATTERN = (
    r"^(.* )?(exports/|profile\.md|hh_resume\.md|resume_.*\.(docx|pdf)|"
    r"letters/(?!.*\.example\.txt$).*\.txt|scripts/com\.hh\..*\.plist)$"
)


class PublicContractTests(unittest.TestCase):
    def test_tracked_files_do_not_include_private_state(self) -> None:
        tracked = run_git("ls-files").stdout.splitlines()
        forbidden_prefixes = ("exports/",)
        forbidden_exact = {
            "profile.md",
            "hh_resume.md",
            "resume_en.docx",
            "resume_en.pdf",
            "resume_ru.docx",
            "resume_ru.pdf",
            "letters/hh_cover_letter.txt",
            "letters/hh_reply_message.txt",
            "scripts/com.hh.apply.plist",
            "scripts/com.hh.reply.plist",
            "scripts/com.hh.update.plist",
        }
        self.assertFalse([path for path in tracked if path.startswith(forbidden_prefixes)])
        self.assertFalse(forbidden_exact.intersection(tracked))
        self.assertIn("letters/hh_cover_letter.example.txt", tracked)
        self.assertIn("scripts/com.hh.apply.plist.template", tracked)

    def test_git_history_does_not_reference_private_paths(self) -> None:
        result = subprocess.run(
            ["rg", PRIVATE_PATH_PATTERN, "--pcre2"],
            input=run_git("rev-list", "--all", "--objects").stdout,
            cwd=REPO_DIR,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_public_text_has_no_basic_pii_patterns(self) -> None:
        pattern = (
            r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|"
            "/" + r"Users/[^[:space:]/]+|"
            r"[0-9][0-9[:space:]]{4,}[[:space:]]*(₽|руб|р\.|RUB)"
        )
        result = subprocess.run(
            ["git", "grep", "-n", "-E", pattern, "--", "."],
            cwd=REPO_DIR,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_launchd_templates_have_only_public_placeholders(self) -> None:
        allowed = {"<repo-path>", "<home-dir>", "<hh-log-path>"}
        for template in sorted((REPO_DIR / "scripts").glob("com.hh.*.plist.template")):
            text = template.read_text(encoding="utf-8")
            placeholders = set(re.findall(r"<(?:repo-path|home-dir|hh-log-path)>", text))
            self.assertTrue(placeholders.issubset(allowed))
            self.assertIn("<repo-path>", placeholders)
            self.assertIn("<hh-log-path>", placeholders)
            self.assertNotIn("/" + "Users/", text)

    def test_fresh_clone_setup_generates_plists_from_templates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public_dir = root / "public"
            home_dir = root / "home"
            fakebin = root / "fakebin"
            public_dir.mkdir()
            (home_dir / ".local" / "bin").mkdir(parents=True)
            fakebin.mkdir()

            archive = subprocess.run(
                ["git", "archive", "HEAD"],
                cwd=REPO_DIR,
                check=True,
                capture_output=True,
            ).stdout
            tar_path = root / "repo.tar"
            tar_path.write_bytes(archive)
            with tarfile.open(tar_path) as tar:
                tar.extractall(public_dir)

            hh_bin = home_dir / ".local" / "bin" / "hh-applicant-tool"
            hh_bin.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
            hh_bin.chmod(0o755)
            launchctl = fakebin / "launchctl"
            launchctl.write_text(
                "#!/usr/bin/env bash\nif [[ \"$1\" == \"list\" ]]; then exit 0; fi\nexit 0\n",
                encoding="utf-8",
            )
            launchctl.chmod(0o755)

            env = os.environ.copy()
            env["HOME"] = str(home_dir)
            env["PATH"] = f"{fakebin}:/usr/bin:/bin"
            subprocess.run(
                ["bash", str(public_dir / "scripts" / "setup_launchd.sh")],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )

            agents_dir = home_dir / "Library" / "LaunchAgents"
            generated = sorted(path.name for path in agents_dir.glob("com.hh.*.plist"))
            self.assertEqual(
                generated,
                ["com.hh.apply.plist", "com.hh.reply.plist", "com.hh.update.plist"],
            )
            for plist in agents_dir.glob("com.hh.*.plist"):
                text = plist.read_text(encoding="utf-8")
                self.assertNotIn("<repo-path>", text)
                self.assertNotIn("<home-dir>", text)
                self.assertNotIn("<hh-log-path>", text)
                self.assertNotIn("/" + "Users/ahardziy", text)
                self.assertIn(str(public_dir), text)


if __name__ == "__main__":
    unittest.main()
