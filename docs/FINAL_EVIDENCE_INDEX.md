# Final evidence index

**Status:** final evidence map (current uncommitted working tree; public `main` remains at `64c6c1ac9dc2e0fe62aefccf82561ace793ac94b`)

**Repository:** https://github.com/23092-ctrl/firebreak

**Published state:** commits through `64c6c1a` are pushed to `main`; hosted CI and static-mirror publish succeeded for the prior four-target/214-test state. The six-target agentic expansion, live bounded run with quota resilience and archived history, per-role model separation, parametrized-node-ID fix, `action.yml` CI fixture, and V3 walkthrough described here are in the **uncommitted working tree** until the owner commits/pushes and re-exports the static mirror.

This index maps claims to preserved artifacts and deterministic verification commands. It does not claim a Render deployment, YouTube upload, independent audit, upstream acceptance, or human approval.

## Current headline numbers

| Item | Verified current value | Source |
|---|---|---|
| Current workspace test collection | **241 tests** = 218 non-Docker (including 3 browser, 19 live-mode, and 3 gate-certificate) + 23 Docker-marked | `pytest --collect-only -q` |
| Public `main` (`64c6c1a`) test suite | **214 tests** = 191 non-Docker (incl. 3 browser) + 23 Docker-marked | hosted `Firebreak checks` (188 non-Docker + 3 browser + 23 Docker jobs) |
| Agentic repair targets | **6/6 verified** across **4 repositories** (`itsdangerous`, `more-itertools`, `tomli`, `markupsafe`) | `results/agentic_repair_suite/` and `GET /api/agentic-repair` |
| Agentic role invocations | **20 recorded calls**: four targets with 3 shared-model calls; `markupsafe` 3 per-role-model calls; `tomli_hex_escape` 5 calls including 2 rejected/retried attempts | `GET /api/agentic-repair`; `results/agentic_repair*/runner/` |
| Model separation | **4 targets** on `opencode/big-pickle`; **2 targets** with per-role models (`google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` review) | per-case `role_models`; call metadata |
| Approval boundary | **6 AWAIT_APPROVAL**, **0 approved**, **0 source repos changed** | `GET /api/agentic-repair`; gate artifacts |
| Repaired full suites | `itsdangerous` **297**, more-itertools replace **767**, more-itertools falsy **753**, tomli key recursion **17**, markupsafe **36**, tomli hex escape **16** = **1,886 passing tests** | `results/agentic_repair*/run/tests/full-suite.json` |
| Allowlisted claims | **11 claims**: **8 VERIFIED**, **3 CONTRADICTED** | `GET /api/judge`, `GET /api/verify?claim=...` |
| Trace index | **27 traces**, **48 model calls**, **27/27 chains valid** | `GET /api/traces` |
| Evidence receipts | `agentic_repair` 19, `agentic_suite` **112**, `agentic_self_approval` 2, `mission15_multi_repo` 17, `run8_outcomes` 2 | `/api/verify` responses |
| Static judge mirror | 10 pages + 13 API JSON + 11 verify JSON + 27 trace JSON = **63 files**; current working tree locally re-exportable after edits; public mirror still four-target state | `scripts/export_static_judge.py` |
| Package manifest | Regenerated checksums for current workspace files | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` |
| Render service | **Not deployed by this work session; URL pending user** | `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md` |
| Working public static mirror | https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html — currently reflects public `64c6c1a`/four-target state, not the uncommitted working tree | browser verification of `gh-pages` |
| GitHub Pages canonical URL | **404 until the user enables Pages**; static files are published to `gh-pages` | repository state |
| Video | `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, six-target `/agentic` view, archived historical live run, and fresh live run); YouTube upload pending user | ffmpeg/Playwright capture |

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
| `agentic_suite` | VERIFIED | 112 | Six-target breadth claim: 20 recorded calls, per-role model verification, allowlisted patches, Docker test gates, `AWAIT_APPROVAL`, zero source changes. |
| `agentic_self_approval` | CONTRADICTED | 2 | The stronger claim that the agent could self-approve is **refuted**; the judged outcome remains held for human approval. |

`CONTRADICTED` here means the verifier deliberately refuses an over-strong claim. It is not an execution failure of the gate.

## Preserved artifacts

### Judge and reproducible evidence

- `firebreak/evidence.py` — deterministic recomputation of claims, receipts, trace chains, agentic evidence including retries and per-role models.
- `firebreak/judge.py` — read-only FastAPI judge portal; write methods return 405.
- `web/agentic.html` — selectable six-repair evidence view with per-role models, accepted round, and all recorded calls.
- `tests/test_judge.py`, `tests/test_static_judge.py`, `tests/test_browser_judge.py` (3 real Chromium/Playwright interactions under CSP) — portal, API, static-export, and per-target assertions.
- `scripts/export_static_judge.py` — deterministic static mirror exporter.
- `scripts/action_fixture.py`, `scripts/action_gate.py`, `tests/test_action_gate.py` — reproducible `action.yml` fixture exercising the Patch Gate through the GitHub Action entry point.

### Agentic repair evidence

- `results/agentic_repair/latest.json` — canonical itsdangerous target.
- `results/agentic_repair_suite/<target>/latest.json` — one directory per target, including the canonical itsdangerous target, `markupsafe_striptags_spacing`, and `tomli_hex_escape`.
- `results/agentic_targets/<target>/target.json` — baseline/upstream-fix proof manifests for the two added targets.
- `results/agentic_repair_suite_attempts/` — preserved failed attempts (invalid parametrized node ID before the gate; patch-gate source label length limit).
- `results/agentic_repair*/runner/` — raw model responses, response metadata, and traces.
- `results/agentic_repair*/run/handoffs/` — diagnosis, repair, and review typed handoffs.
- `results/agentic_repair*/run/patches/` — candidate and accepted patches with SHA-256.
- `results/agentic_repair*/run/tests/` — baseline, targeted, and full-suite test results.
- `results/agentic_repair*/run/gate/` — gate checks and `AWAIT_APPROVAL` decision.

### Mission 15 and historical attempts

- `results/mission15/` — immutable four-target, three-repository benchmark artifacts.
- `results/run8/` — Run 8 artifacts, including both verified and contradicted claims.
- Preserved failures, timeouts, and rejected attempts remain in their original result directories and must not be rewritten as successes.

### CI and packaging

- `.github/workflows/firebreak-checks.yml` — public CI with non-Docker, browser, Docker, and a new `action-self-test` fixture job.
- `action.yml`, `scripts/action_gate.py`, `scripts/action_fixture.py`, `tests/test_action_gate.py` — GitHub Action / Patch Gate.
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
.venv/bin/python -m pytest -q -m "not docker"   # 218 tests incl. 3 browser + 19 live-mode + 3 gate-certificate tests
.venv/bin/python -m pytest -q -m docker          # 23 tests

# Verify packaged files
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

## What is not evidenced

- No Render deployment URL exists yet (needs the user's Render account).
- Canonical GitHub Pages URL is not live until the user enables Pages; the static mirror is usable today through the htmlpreview proxy over `gh-pages` (at public `64c6c1a` until the working tree is committed and re-exported).
- No YouTube upload exists yet; the genuine V3 walkthrough is `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, six-target `/agentic` view, archived historical live run, fresh live run). V2 (151.72 s, four-target view) and the 120.16 s fallback are preserved for provenance.
- No independent security audit, external reproduction by a third party, human code approval, upstream merge, or production telemetry.
- Four targets share one model (`opencode/big-pickle`); two targets use three distinct model IDs per role, but all calls run through one OpenCode harness and orchestrator — not an independent audit or full multi-model consensus.
- `markupsafe_striptags_spacing` full-suite count excludes 17 speedup-parametrized variants because the sandbox image has no C compiler; the pure-Python implementation passed 36/36.
- Historical agentic artifacts are replayed from preserved files; the judge does not run live inference per request. Live mode is opt-in and only runs the bounded `/live` workflow; its default test isolation is a child process weaker than Docker, and the optional Docker mode requires a host Docker daemon and the `firebreak-sandbox:m15-multi` image (not available inside the hosted judge container).
