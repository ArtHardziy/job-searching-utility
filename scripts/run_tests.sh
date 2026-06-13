#!/usr/bin/env bash
# Runs the repository's safe local test suite without touching real hh actions.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$DIR/.." && pwd)"

cd "$REPO_DIR"

bash -n scripts/*.sh
python3 -m py_compile \
  scripts/export_hh_stats.py \
  scripts/hh_apply_with_patch.py \
  scripts/hh_reply_with_patch.py \
  scripts/serve_hh_ui.py
python3 -m unittest discover -s tests -p 'test_*.py'
