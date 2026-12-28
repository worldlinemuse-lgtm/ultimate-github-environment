#!/bin/sh
set -eu
python3 -m compileall -q native pages
if [ -d _site ]; then mv _site "$(mktemp -d)/previous-site"; fi
python3 pages/build_registry.py --output "_site" --sha "${GITHUB_SHA:-$(git rev-parse HEAD)}"
python3 tests/test_release.py
python3 tests/test_native.py
python3 tests/test_r2.py
node tests/test_agent.mjs
node --test tests/lab/*.test.mjs
python3 tests/test_lab_tasks.py
python3 tests/test_workers.py
python3 tests/test_creations.py
python3 tests/test_editor_bridge.py
python3 tests/browser_smoke.py
python3 tests/pages_browser.py
