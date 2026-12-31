#!/usr/bin/env bash
# Post-deployment smoke test for the read-only Firebreak Render judge.
# Usage: deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://your-service.onrender.com
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: $0 https://your-service.onrender.com" >&2
  exit 2
fi

BASE="${1%/}"
if [[ "$BASE" != http://* && "$BASE" != https://* ]]; then
  echo "base URL must start with http:// or https://" >&2
  exit 2
fi

TMP="$(mktemp -d)"
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

fetch() {
  local path="$1" out="$2"
  if ! curl -fsS --max-time 25 "$BASE$path" -o "$TMP/$out"; then
    echo "FAIL: GET $path" >&2
    exit 1
  fi
}

echo "== Firebreak post-deployment smoke: $BASE =="

fetch /healthz healthz.json
fetch / index.html
fetch /judge judge.html
fetch /workflow workflow.html
fetch /mission15 mission15.html
fetch /agentic agentic.html
fetch /playground playground.html
fetch /ai-repair ai-repair.html
fetch /compare compare.html
fetch /repo-guard repo-guard.html
fetch /traces traces.html
fetch /live live.html
fetch /api/judge judge.json
fetch /api/agentic-repair agentic.json
fetch /api/traces traces.json
fetch /api/live live.json
fetch /api/mission15 mission15.json
fetch "/api/verify?claim=agentic_repair" verify_agentic_repair.json
fetch "/api/verify?claim=agentic_suite" verify_agentic_suite.json
fetch "/api/verify?claim=agentic_self_approval" verify_agentic_self_approval.json
fetch "/api/verify?claim=mission15_multi_repo" verify_mission15_multi_repo.json
fetch "/api/verify?claim=run8_outcomes" verify_run8_outcomes.json

python3 - "$TMP" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])

def load(name):
    return json.loads((root / name).read_text(encoding="utf-8"))

health = load("healthz.json")
assert health == {"ok": True, "mode": "read-only"}, health

pages = {
    "index.html": "AI writes the patch.",
    "judge.html": "AI writes the patch.",
    "workflow.html": "End-to-end verification workflow",
    "mission15.html": "Mission 15",
    "agentic.html": "Agentic repair",
    "playground.html": "Firebreak in 30 seconds.",
    "ai-repair.html": "Big Pickle wrote the fix.",
    "compare.html": "Same incident. Same candidate. Two paths.",
    "repo-guard.html": "Real Git. Real pytest.",
    "traces.html": "Inspect the agent, not just the verdict.",
    "live.html": "Run the agent gate live",
}
for name, marker in pages.items():
    text = (root / name).read_text(encoding="utf-8")
    assert marker in text, f"{name}: missing marker {marker!r}"
assert "renderCase" in (root / "agentic.html").read_text(encoding="utf-8")

judge = load("judge.json")
claim_ids = [item["id"] for item in judge.get("claims", [])]
expected_ids = [
    "run8_outcomes", "run8_chain", "bigpickle_repair",
    "bigpickle_autonomous", "bigpickle_full_suite", "additional_targets",
    "mission14_full_suite_closure", "mission15_multi_repo",
    "agentic_repair", "agentic_suite", "agentic_self_approval",
]
assert claim_ids == expected_ids, claim_ids

expected_outcomes = {
    "verify_agentic_repair.json": "VERIFIED",
    "verify_agentic_suite.json": "VERIFIED",
    "verify_agentic_self_approval.json": "CONTRADICTED",
    "verify_mission15_multi_repo.json": "VERIFIED",
    "verify_run8_outcomes.json": "VERIFIED",
}
for name, outcome in expected_outcomes.items():
    payload = load(name)
    assert payload.get("outcome") == outcome, (name, payload.get("outcome"))

suite_verify = load("verify_agentic_suite.json")
assert len(suite_verify.get("receipts") or []) == 112, len(suite_verify.get("receipts") or [])

agentic = load("agentic.json")
suite = agentic.get("suite") or {}
totals = suite.get("totals") or {}
assert totals.get("targets") == 6
assert totals.get("verified_targets") == 6
assert totals.get("independent_repos") == 4
assert totals.get("model_calls") == 20
assert totals.get("multi_model_targets") == 2
assert totals.get("awaiting_approval") == 6
assert totals.get("approved") == 0
assert totals.get("source_repos_changed") == 0
assert (agentic.get("claim") or {}).get("outcome") == "VERIFIED"
assert (suite.get("claim") or {}).get("outcome") == "VERIFIED"
cases = suite.get("cases") or []
assert {c.get("id") for c in cases} == {
    "itsdangerous_year_overflow", "more_itertools_replace_empty",
    "more_itertools_falsy_exc", "tomli_key_recursion",
    "markupsafe_striptags_spacing", "tomli_hex_escape",
}
for case in cases:
    assert case.get("verified") is True, case.get("id")
    assert case.get("diagnosis", {}).get("outcome") == "ROOT_CAUSE_IDENTIFIED"
    assert case.get("review", {}).get("decision") == "ACCEPT"
    assert case.get("patch_text", "").startswith("diff --git")
    assert case.get("gate_decision") == "AWAIT_APPROVAL"
    assert case.get("approved") is False
    assert case.get("source_repo_changed") is False
    roles = [call.get("role") for call in case.get("calls", [])]
    assert list(dict.fromkeys(roles)) == ["diagnosis", "repair", "review"]
    assert len(roles) == case.get("model_calls")
    assert len(case.get("gate_checks") or []) >= 8

traces = load("traces.json")
assert traces.get("count") == 27, traces.get("count")
trace_items = traces.get("traces") or []
assert len(trace_items) == 27
assert sum(item.get("model_calls", 0) for item in trace_items) == 48
assert sum(1 for item in trace_items if (item.get("chain") or {}).get("ok")) == 27

mission15 = load("mission15.json")
assert (mission15.get("claim") or {}).get("outcome") == "VERIFIED"
assert (mission15.get("totals") or {}).get("approved") == 0
assert (mission15.get("totals") or {}).get("source_repos_changed") == 0

live = load("live.json")
assert live.get("mode") in ("read-only", "read-only+live-bounded"), live.get("mode")
if live.get("mode") == "read-only":
    assert not live.get("enabled"), live.get("enabled")
    assert "disabled" in str(live.get("reason", "")).lower() or live.get("enabled") is False
cached = live.get("last_success")
if cached is not None:
    assert cached.get("source") == "archive", cached.get("source")
    assert cached.get("run_id") == "df2c0b485061", cached.get("run_id")
    result = cached.get("result") or {}
    assert result.get("state") == "AWAITING_APPROVAL", result.get("state")
    assert result.get("approved") is False
    assert result.get("stub") is False
    assert (result.get("execution") or {}).get("real_model_calls") is True

print("JSON and page assertions: OK")
print("  claims: 11 | agentic suite: 6/6 verified, 20 calls, 0 approvals/changes")
print("  traces: 27 | calls: 48 | verified chains: 27")
print(f"  live: mode={live.get('mode')} | archived last_success={bool(cached)}")
PY

for path in "/api/judge" "/api/agentic-repair" "/api/verify?claim=agentic_suite"; do
  code="$(curl -sS --max-time 25 -o /dev/null -w '%{http_code}' -X POST "$BASE$path")"
  if [[ "$code" != "405" ]]; then
    echo "FAIL: POST $path returned $code, expected 405" >&2
    exit 1
  fi
done
echo "Read-only POST rejection: OK (405)"

if grep -R -n -E '/home/|/Users/|C:\\\\Users' "$TMP"/*.json >/dev/null 2>&1; then
  echo "FAIL: host-local path found in API JSON" >&2
  grep -R -n -E '/home/|/Users/|C:\\\\Users' "$TMP"/*.json >&2 || true
  exit 1
fi
echo "Host-local path scan: OK"

echo "PASS: deployed Firebreak judge smoke test"
