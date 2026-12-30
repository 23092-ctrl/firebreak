# Firebreak final release audit

- **Date:** 2026-12-24
- **Repository:** `/home/cheikh/projects/firebreak`
- **Git baseline:** `HEAD` = `adb64ef` plus the uncommitted hardening, Run 3 completion, and documentation in the working tree.
- **Scope:** final release-blocker audit; no feature, architecture, or benchmark changes.
- **Verdict:** No release-blocking defect found in the audited scope. Release preparation is ready, subject to the uncommitted-worktree and manual-demo caveats below.

Status terms: **VERIFIED** = reproduced with command/output in this audit or an earlier recorded pass; **PARTIALLY VERIFIED** = some conditions remain unchecked; **UNVERIFIED** = not independently checked; **BLOCKED** = cannot proceed in this environment.

## Gate results

| Gate | Status | Evidence |
|---|---|---|
| Historical Run 3 artifact audit | **VERIFIED** | Existing committed rows unchanged; completed run is an append-only continuation of an in-progress run. See below. |
| Patch identity E2E | **VERIFIED** | Real Docker shadow verification plus real policy gate: unchanged patch promotes; changed patch reusing old proof is rejected. |
| Browser regression | **VERIFIED** | Two full rules-agent incidents in headless Chromium; no console/page/request errors; reset clears stale incident view. |
| Clean documented startup | **VERIFIED** | README documents direct Python startup (no Compose files exist); started in 8 s, served UI/API, handled incidents, then stopped and cleaned up. |
| Non-Docker tests | **VERIFIED** | `47 passed, 13 deselected in 4.56s` during this audit. |
| Docker integration tests | **VERIFIED (earlier pass, not rerun)** | `13 passed` in `442.04s` in the preceding closure pass; no Python changes made during this audit. |
| Analysis/compile/diff hygiene | **VERIFIED** | Run 3 and Run 4 analyses match their stored `bench_analysis.md`; `compileall` passes; `git diff --check` passes. |
| Post-Run 4 hardening benchmark coverage | **UNVERIFIED (by design)** | Full 45-incident benchmark was not rerun. Run 4 remains measured on `adb64ef` plus `CODE_DIFF.patch`; later hardening is covered by tests only and is disclosed in the submission draft. |
| Commit / push / publish / deploy | **NOT PERFORMED** | Explicitly excluded by the task instructions. |
| Demo video | **NOT DONE — manual task** | Recording walkthrough is prepared in `docs/DEMO_SCRIPT.md`; no video was recorded. |

## 1. Historical Run 3 provenance — VERIFIED

**Finding:** the working-tree changes to `results/run3` are not edits to previously recorded measurements. They are the completion of a benchmark run that was already active when two commits captured partial output.

Timeline and Git facts:

- `results/run3/COMMIT` records measured code `cabf7be`; the run's log starts at `21:56:06` UTC and ends at `22:56:44` UTC.
- Commit `69de7b2` landed at `22:09:42` UTC during the run. It committed:
  - 9 `bench.jsonl` rows covering only seed 100;
  - 9 `bench.log` lines;
  - 6 seed-100 incident DBs.
- Commit `adb64ef` landed at `22:10:00` UTC, also during the run. It added `results/run3/bench_incidents/rules-bad_deploy-101.db`.
- At `HEAD`, that DB has 14 events, ends in `VERIFYING_RECOVERY`, and has last event timestamp `22:09:58.616` UTC. The completed working-tree DB has 16 events, ends in `RESOLVED`, and its head `92bdc72998e4a85e33e03209704cb4832837dddca725010c1177d15e3cf5b667` equals the `head` field of the corresponding completed `bench.jsonl` row.
- The working-tree `bench.jsonl` has 45 rows. Its first 9 rows are byte/JSON-identical to `HEAD`; `git diff --numstat` shows only 36 added lines for seeds 101–104. `bench.log` has only appended lines (36 run lines plus 10 summary lines); its first 9 lines are unchanged.
- The completed working tree has 30 incident DBs (15 rules + 15 firebreak). The 15 naive rows intentionally have no DB because `run_naive` uses an in-memory `Store`.
- Read-only chain audit: all 30 Run 3 DBs and all 30 Run 4 DBs pass `verify_chain`, and each DB's final event hash and state match its corresponding JSON row. Result: `run3 rows 45 dbs checked 30 naive_no_db 15 problems []`; same for Run 4.

Handling:

- Nothing in `results/run3` or `results/run4` was overwritten, restored, or normalized.
- A provenance note was added to `results/run3/README.md`; no benchmark rows were changed.
- Important repository caveat: the completed 45-row Run 3 output and 30 DBs exist only in the working tree, not in any commit. `HEAD` still contains the partial mid-run snapshot. If the repository state is published later, the intended full working-tree files must be committed deliberately.

## 2. Patch identity enforcement — VERIFIED

A targeted real-Docker E2E run used the real application primitives, not mocked gate decisions:

1. Started `patchid-prod` on port `18595` from the healthy baseline.
2. Deployed `inventory v2` to create schema drift, ran request traffic, and selected real failing/regression requests.
3. Generated a checkout code patch with `actions.parse` and `actions.candidate_specs`.
4. Ran real `shadow.verify` with the previous inventory release for V6 compatibility against 30 failing and 30 regression requests.
5. Recorded the verified specs hash and action hash.
6. Evaluated the real `policy.evaluate` gate for the unchanged patch with a bound approval.
7. Modified the patch after verification by changing the replacement line, generated the new candidate, and attempted to reuse the earlier verification proof and hash.

Observed result:

- Integration verdict: all `V1`–`V6` checks `PASS`; `verdict_passed=true`.
- Original patch:
  - action hash `4bcb015699a1`
  - specs hash `127d7ae2f7781658`
  - release `v1-p4bcb015699a1`
  - gate decision **PROMOTE** with `P5_shadow_proof:PASS` and `P7_human_approval:PASS`.
- Modified patch:
  - action hash `347e5ba34c0d`
  - specs hash `ee60bace1fd6c277`
  - release `v1-p347e5ba34c0d`
  - reusing verified proof hash `127d7ae2f7781658`: gate decision **REJECT**, with `P5_shadow_proof:FAIL` and detail `shadow verdict belongs to a different candidate (hash mismatch)`.
- Production was not changed by the rejected modified patch: checkout remained `v1` and inventory remained `v2`.
- The temporary environment and generated candidate releases were removed after the test.

## 3. Browser regression — VERIFIED

The README startup procedure was used with `FIREBREAK_AGENT=rules`. A headless Chromium session loaded `http://127.0.0.1:8080` and drove the real UI:

- Initial state: **Healthy: 0% errors, p95 11.5 ms**; agent selector `rules`; policy UI loaded.
- First full UI fault **Ship a bad checkout release** resolved as `INC-20261224-180004-9fae`: state `RESOLVED`, shadow replay passed (25 failing + 40 working requests), gate `PROMOTE`, record intact (16 events).
- Selected an older past incident (`INC-20261224-180002-f672`) to establish a stale incident view, then clicked **Restore healthy system**.
- Reset returned the API to healthy baseline (`checkout v1`, `inventory v1`, `INV_TIMEOUT=1.0`, not busy) and the UI to Healthy.
- Second full UI fault resolved as `INC-20261224-180038-0452`; its timeline title switched to the new incident ID and its final API record verified with 16 events, confirming the reset cleared the previous viewed incident.
- Browser error capture: console errors `[]`, page errors `[]`, failed requests `[]`.
- Screenshots for the run were written only to `/tmp` (`/tmp/fb_browser_initial.png`, `/tmp/fb_browser_first_resolved.png`, `/tmp/fb_browser_second_resolved.png`) and are not submission artifacts.

## 4. Clean documented startup — VERIFIED (documented direct-Python procedure)

- Repository search found no `docker-compose*` file and no `Makefile`. Docker Compose is not part of this project's documented startup.
- `README.md` documents: pull/use `python:3.14-slim`, create the virtual environment, then run `.venv/bin/python -m firebreak.server` (or with `FIREBREAK_AGENT=rules`). Docker image `python:3.14-slim` was already present locally.
- Before start, no containers or networks labeled `firebreak=1` remained.
- Started with the README command `FIREBREAK_AGENT=rules .venv/bin/python -m firebreak.server`.
  - Uvicorn startup completed and `/api/state` returned HTTP 200 after ~8 seconds.
  - Fresh baseline response: `checkout v1` with `INV_TIMEOUT=1.0`, `inventory v1`, no fault, autopilot on, agent `rules`, policy version `2026-12-23.1`.
- The browser run then completed two full bad-deploy incidents and a reset, as recorded above.
- After verification, the server was stopped and only the documented demo containers/network were removed (`fb-demo-prod-checkout`, `fb-demo-prod-inventory`, `fb-demo-prod`). No unrelated containers or result files were deleted.

## 5. Recorded verification and remaining caveats

- Prior closure test pass (before this audit's docs-only changes): `47 passed` non-Docker, `13 passed` Docker, `compileall` clean, Run 4 analysis matched, `git diff --check` clean.
- This audit reran `pytest -q -m "not docker"` (`47 passed, 13 deselected`), Run 3 and Run 4 analysis diffs (both match), DB chain/head/state checks for all 60 non-naive DBs (no problems), `compileall`, and `git diff --check`.
- No full benchmark rerun was performed; that restriction was intentional. The current working tree has test evidence for the post-Run 4 hardening, but its benchmark performance is **UNVERIFIED** and is disclosed as such.
- `HEAD` was not advanced; no commit, push, publish, or deployment was performed. The completed Run 3 files, final audit, and hardening remain in the working tree.
- Remaining non-code release tasks are manual: record the demo video using `docs/DEMO_SCRIPT.md`, decide and perform the intended Git commit, and publish only through the normal submission channel.
