#!/usr/bin/env bash
# Reproducible external smoke/full check for the Firebreak submission package.
# Usage: scripts/external_smoke.sh [smoke|full]
# smoke: source fingerprint, CLI surface, mock-GitHub integration, non-Docker tests.
# full:  the same plus the repository's Docker-marked integration tests.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
MODE="${1:-smoke}"
if [[ ! -x "$PY" ]]; then
  echo "missing Python environment: $PY (set PYTHON=... or follow docs/EXTERNAL_TEST_GUIDE.md)" >&2
  exit 2
fi
if [[ "$MODE" != "smoke" && "$MODE" != "full" ]]; then
  echo "usage: $0 [smoke|full]" >&2
  exit 2
fi

echo "== Firebreak external validation: mode=$MODE =="
echo "commit=$(git rev-parse HEAD 2>/dev/null || echo unknown)"
"$PY" --version
"$PY" -m firebreak.github_integration --help >/dev/null
echo "github integration CLI: ok"

if [[ "$MODE" == "full" ]]; then
  "$PY" -m pytest -q
else
  "$PY" -m pytest -q -m "not docker"
fi
echo "tests: ok"

if [[ "$MODE" == "full" ]]; then
  cat <<'EOF'
Docker tests passed. Continue the manual external-platform check in docs/EXTERNAL_TEST_GUIDE.md:
  1. Start Ollama with qwen2.5:3b and the loopback console, then exercise one bad_deploy incident.
  2. Exercise the restricted GitHub integration only against an authorized disposable repository.
Live external GitHub publication has NOT been exercised by this script.
EOF
fi
