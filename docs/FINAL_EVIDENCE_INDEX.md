# Final evidence index

**Status:** final local sprint evidence map  
**Repository:** https://github.com/23092-ctrl/firebreak  
**Public baseline commit:** `5bee2e8fc450b459bf626617518477fddd8921cf`  
**Local state:** final sprint edits and these documents are uncommitted until the user publishes them.

This index maps public claims to preserved artifacts and deterministic verification commands. It does not claim a Render deployment, YouTube upload, independent audit, upstream acceptance, or human approval.

## Current headline numbers

| Item | Verified current value | Source |
|---|---|---|
| Current workspace test suite | **214 tests** = 191 non-Docker (including 3 browser) + 23 Docker-marked | `pytest --collect-only -q` |
| Public `main` (`5bee2e8`) test suite | **200 tests** = 177 non-Docker + 23 Docker-marked | hosted `Firebreak checks` |
| Agentic repair targets | **4/4 verified** across **3 repositories** | `results/agentic_repair_suite/` and `GET /api/agentic-repair` |
| Agentic role invocations | **12 separate calls** (3 roles × 4 targets) | `GET /api/agentic-repair`; `results/agentic_repair*/runner/` |
| Approval boundary | **4 AWAIT_APPROVAL**, **0 approved**, **0 source repos changed** | `GET /api/agentic-repair`; gate artifacts |
| Repaired full suites | `itsdangerous` **297**, more-itertools replace **767**, more-itertools falsy **753**, tomli **17** = **1,834 passing tests** | `results/agentic_repair*/run/tests/full-suite.json` |
| Allowlisted claims | **11 claims**: **8 VERIFIED**, **3 CONTRADICTED** | `GET /api/judge`, `GET /api/verify?claim=...` |
| Trace index | **27 traces**, **48 model calls**, **27/27 chains valid** | `GET /api/traces` |
| Evidence receipts | `agentic_repair` 19, `agentic_suite` 72, `agentic_self_approval` 2, `mission15_multi_repo` 17, `run8_outcomes` 2 | `/api/verify` responses |
| Static judge mirror | 9 pages + 12 API JSON + 11 verify JSON + 27 trace JSON = **50 JSON files** | `gh-pages` / `scripts/export_static_judge.py` |
| Package manifest | Regenerated checksums for final workspace files | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` |
| Render service | **Not deployed by this work session; URL pending user** | `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md` |
| GitHub Pages URL | **404 until the user enables Pages**; static files are published to `gh-pages` | repository state |

## Claim verification table

| Claim id | Outcome | Receipts | What it proves / does not prove |
|---|---|---:|---|
| `run8_outcomes` | VERIFIED | 2 | Preserved Run 8 outcomes match recorded artifacts. |
| `run8_chain` | VERIFIED | 3 | Recorded trace-chain integrity for Run 8 artifacts. |
| `bigpickle_repair` | VERIFIED | 3 | Preserved Big Pickle repair artifact and patch digest. |
| `bigpickle_autonomous` | CONTRADICTED | 2 | The stronger autonomous-repair claim is **not** supported; it is recorded as refuted, not hidden. |
| `bigpickle_full_suite` | CONTRADICTED | 1 | Full-suite claim is contradicted by preserved evidence. |
| `additional_targets` | VERIFIED | 6 | Additional target artifacts verify as recorded. |
| `mission14_full_suite_closure` | VERIFIED | 5 | Mission 14 full-suite closure artifact verifies. |
| `mission15_multi_repo` | VERIFIED | 17 | Four targets across three repositories reached the approval gate with zero approvals and zero source changes. |
| `agentic_repair` | VERIFIED | 19 | Canonical role-separated itsdangerous repair: typed handoffs, patch digest, 7/7 targeted and 297/297 full-suite Docker tests, `AWAIT_APPROVAL`. |
| `agentic_suite` | VERIFIED | 72 | Four-target breadth claim: 12 calls, allowlisted patches, Docker test gates, `AWAIT_APPROVAL`, zero source changes. |
| `agentic_self_approval` | CONTRADICTED | 2 | The stronger claim that the agent could self-approve is **refuted**; the judged outcome remains held for human approval. |

`CONTRADICTED` here means the verifier deliberately refuses an over-strong claim. It is not an execution failure of the gate.

## Preserved artifacts

### Judge and reproducible evidence

- `firebreak/evidence.py` — deterministic recomputation of claims, receipts, trace chains, agentic evidence.
- `firebreak/judge.py` — read-only FastAPI judge portal; write methods return 405.
- `web/agentic.html` — selectable four-repair evidence view (`itsdangerous_year_overflow`, `more_itertools_replace_empty`, `more_itertools_falsy_exc`, `tomli_key_recursion`).
- `tests/test_judge.py` (16), `tests/test_static_judge.py` (3), `tests/test_browser_judge.py` (3, real Chromium/Playwright interactions under strict CSP) — portal, API, static-export, and per-target assertions.
- `scripts/export_static_judge.py` — deterministic static mirror exporter.

### Agentic repair evidence

- `results/agentic_repair/latest.json` — canonical itsdangerous target.
- `results/agentic_repair_suite/<target>/latest.json` — one directory per target, including the canonical itsdangerous target.
- `results/agentic_repair*/runner/` — raw model responses, response metadata, and traces.
- `results/agentic_repair*/run/handoffs/` — diagnosis, repair, and review typed handoffs.
- `results/agentic_repair*/run/patches/` — candidate and accepted patches with SHA-256.
- `results/agentic_repair*/run/tests/` — baseline, targeted, and full-suite test results.
- `results/agentic_repair*/run/gate/` — gate checks and `AWAIT_APPROVAL` decision.

### Mission 15 and historical attempts

- `results/mission15/` — multi-repository benchmark artifacts.
- `results/run8/` — Run 8 artifacts, including both verified and contradicted claims.
- Preserved failures, timeouts, and rejected attempts remain in their original result directories and must not be rewritten as successes.

### CI and packaging

- `.github/workflows/firebreak-checks.yml` — public CI with non-Docker and Docker test jobs.
- `action.yml`, `scripts/action_gate.py`, `tests/test_action_gate.py` — GitHub Action / Patch Gate.
- `docs/SUBMISSION_PACKAGE_MANIFEST.md` — package contents.
- `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` — final checksum manifest.

## Verification commands

From repository root, with dependencies installed:

```bash
# Inspect all claims and their outcomes
.venv/bin/python - <<'PY'
from firebreak import evidence
for claim in evidence.judge_summary()["claims"]:
    result = evidence.verify_claim(claim["id"])
    print(result["id"], result["outcome"], len(result.get("receipts", [])))
PY

# Run portal/static/browser tests and both test partitions
.venv/bin/python -m pytest -q tests/test_judge.py tests/test_static_judge.py tests/test_browser_judge.py
.venv/bin/python -m pytest -q -m "not docker"   # 191 tests incl. 3 browser tests
.venv/bin/python -m pytest -q -m docker          # 23 tests

# Verify packaged files
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

## What is not evidenced

- No live public Render URL has been verified here.
- No public GitHub Pages URL is live until the user enables Pages (the `gh-pages` branch files exist).
- No genuine browser-recorded V2 video exists; the preserved fallback video is `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s).
- No independent security audit, external reproduction by a third party, human code approval, upstream merge, or production telemetry.
- Agentic roles share one model runtime (`opencode/big-pickle`); this is role separation, not multi-vendor or multi-model consensus.
- Historical agentic artifacts are replayed from preserved files; the judge does not run live inference per request.
