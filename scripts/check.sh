#!/usr/bin/env bash
# Everything that must be green before a push: frontend build is up to date, bundles parse, all tests pass.
# Used by .githooks/pre-push (enable once: git config core.hooksPath .githooks).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 frontend_src/build.py >/dev/null
if ! git diff --quiet -- custom_components/family_planer/frontend; then
  echo "✗ The frontend bundle was out of date – it has been rebuilt now. Commit it and push again." >&2
  exit 1
fi
for f in custom_components/family_planer/frontend/*.js; do node --check "$f"; done
python3 -m pytest -q tests
echo "✓ build up to date, bundles parse, all tests green"
