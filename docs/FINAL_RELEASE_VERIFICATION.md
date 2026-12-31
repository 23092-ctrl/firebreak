# Final release verification

**Verification date:** 2026-12-31 (UTC)

**Workspace:** `/home/cheikh/projects/firebreak` (six-target agentic suite + live bounded run are **uncommitted** in the working tree)

**Public `main`:** `64c6c1ac9dc2e0fe62aefccf82561ace793ac94b` (pushed to https://github.com/23092-ctrl/firebreak; prior four-target / 214-test state). Commit and push the current working tree before claiming the six-target/live state as public.

**Environment:** Python 3.12.16 in `.venv`; system Python 3.14.10 with Playwright; Docker 29.10.1; Node v26.14.0; Chromium 158.0.8127.107; Linux.

## Verification matrix (current working tree)

| Check | Command | Result |
|---|---|---|
| Test collection | `.venv/bin/python -m pytest tests --collect-only -q` | **241 tests collected**: 218 non-Docker (including 3 browser, 19 live-mode, and 3 gate-certificate tests) + 23 Docker |
| Non-Docker tests (local) | `.venv/bin/python -m pytest -q -m "not docker"` | **218 passed, 23 deselected in 153.83 s** |
| Docker-marked tests (local) | `.venv/bin/python -m pytest -q -m docker` | **23 passed, 218 deselected in 597.25 s** |
| Focused live/static tests after quota/timestamp fixes | `.venv/bin/python -m pytest -q tests/test_static_judge.py tests/test_live_run.py` | **23 passed in 50.15 s** (19 live + 4 static/export) |
| Transient live-test timestamp flake | `.venv/bin/python -m pytest -q tests/test_live_run.py::test_real_runner_live_run_provenance_and_quota_recovery` | **1 passed 3/3 runs** after fixing one shared completion timestamp in `firebreak/live_run.py` |
| Agentic workflow / action gate | included in the 218 non-Docker run | Passed |
| Gate Certificate and action workflow | `.venv/bin/python -m pytest -q tests/test_action_gate.py tests/test_patch_gate.py` | **20 passed in 30.85 s**; action emits `gate_certificate.json`, offline verifier accepts it, tampered artifact and incident DB fail, and the workflow now uses `steps.gate.outputs.artifact` instead of the missing `gate_result.json` |
| Static export | `.venv/bin/python scripts/export_static_judge.py --out /tmp/fb-static-scan` | Exit 0; **10 pages**, **13 API JSON**, **11 verify JSON**, **27 trace JSON**, plus `build-info.json`; **63 files total** |
| Static site privacy scan | regex scan of exported site | 0 secret/key/host-path/temp-path hits; `/api/live.json` is disabled/read-only with the archived `df2c0b485061` run |
| Python compile | `.venv/bin/python -m compileall -q firebreak tests scripts` | Passed |
| Whitespace check | `git diff --check` | Passed (no output) |
| Container build | `docker build -t firebreak-judge:final-20261231 .` | Built from current tree; image ID `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b`, size **377,772,320 bytes** (379 MB) |
| Container smoke (read-only) | `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh http://127.0.0.1:18085` | **PASS**: 10 pages, 11 claims, 6/6 verified agentic suite, 27 traces, archived live run present, POST 405, no host-path leaks |
| Container security | `docker inspect` + `docker exec` | `user=65534:65534`, `read_only=true`, `cap_drop=[ALL]`, `security-opt=no-new-privileges:true`, `CapPrm/CapEff=0`, `NoNewPrivs=1`, `/app` write denied, `/tmp` tmpfs only |
| Container live-enabled smoke | second read-only container with invalid key, `FIREBREAK_LIVE_ENABLED=1` | `/api/live` `enabled=true`, mode `live-bounded`, archive `df2c0b485061`; non-JSON `415`, cross-origin `403`, run `7fbf61c1ee43` failed cleanly on `400 API key invalid`; prior archive preserved; 0 key leaks in response or logs |
| Image secret/host-path scan | offline `docker run --network none` grep over `/app` | 0 secret patterns (`AIza…` key, `sk-…`, `Bearer …`, key assignments); host path remains only in two checksummed internal provenance files (`results/mission12_big_pickle_trial/opencode_model_provenance.json`, `results/run8/manifest.json`), which are identical to the public repository and are not served in any HTTP response (smoke path scan passes) |
| Checksums | `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` | Regenerated after final edits and verified; entry count in `docs/SUBMISSION_PACKAGE_MANIFEST.md` |
| Prior hosted CI on `64c6c1a` | GitHub Actions run `52738713799` | Green for the prior **four-target / 214-test** state (188 non-Docker, 3 browser, 23 Docker); current working tree not yet pushed |

## Container smoke details

The final container was launched from the fresh image with:

```bash
docker run -d --name firebreak-judge-final \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -e PORT=18085 -e FIREBREAK_JUDGE_ALLOWED_HOSTS=127.0.0.1:18085 \
  -p 127.0.0.1:18085:18085 firebreak-judge:final-20261231
```

The updated smoke script confirmed:

- `/healthz` → `{"ok":true,"mode":"read-only"}`;
- all 10 page URLs returned `200` with expected markers, including `/live` (`Run the agent gate live`);
- `/api/agentic-repair` reports **6/6 verified targets across 4 repositories, 20 model calls, 2 multi-model targets, 6 `AWAIT_APPROVAL`, 0 approved, 0 source repositories changed**;
- `/api/judge` lists all 11 allowlisted claims;
- `/api/verify?claim=agentic_repair` → `VERIFIED`; `agentic_suite` → `VERIFIED` (**112 receipts**); `agentic_self_approval` → `CONTRADICTED`; `mission15_multi_repo` → `VERIFIED`; `run8_outcomes` → `VERIFIED`;
- `/api/traces` → 27 traces, 48 model calls, 27/27 valid chains;
- `/api/mission15` → 0 approvals, 0 source changes;
- `/api/live` → disabled/read-only with `last_success.run_id=df2c0b485061`, source `archive`, state `AWAITING_APPROVAL`, `approved=false`, `stub=false`, real model calls;
- `POST /api/judge`, `POST /api/agentic-repair`, `POST /api/verify?...` → `405` when live mode is off;
- no `/home/`, `/Users/`, or `C:\\Users` paths in API JSON;
- the Docker health check reported `healthy`, and the smoke script printed `PASS: deployed Firebreak judge smoke test`.

## Live-mode verification performed this session

- **Real fresh live success:** `results/live_runs/df2c0b485061` — started `2026-12-31T07:15:07Z`, finished `07:15:30Z` (23.27 s), 5 calls, 2 real quota-exhausted (`quota_exhausted`) fallbacks (repair `gemini-3.5-flash` → `gemini-3.1-flash-lite`; review `gemini-3.6-flash` → `gemini-3.1-flash-lite`), 0 same-model retries, full suite 36/36, `AWAITING_APPROVAL`, `approved=false`, source unchanged. This archive is copied (public/case only) into the judge image for the historical fallback.
- **Earlier real success preserved:** `results/live_runs/12b614cf23a0` — 5 calls, 69.29 s, two 503 fallbacks, 36/36, `AWAITING_APPROVAL`.
- **Fresh run during V3 recording:** `924f4c67c889` (local temporary archive, not committed) — 5 calls, 28.35 s, 2 real quota fallbacks, 36/36, `AWAITING_APPROVAL`, `approved=false`.
- **Real Docker-isolated attempt:** `FIREBREAK_LIVE_TEST_ISOLATION=docker` on the host ran baseline and targeted markupsafe tests with `isolation.backend=docker`, then the review fallback chain was exhausted by real 429/503/timeouts and the run failed safely after 8 calls with no `public.json` and nothing approved (temporary archive, not committed).
- **Docker-isolated deterministic stub:** `itsdangerous_year_overflow` stub with `FIREBREAK_LIVE_TEST_ISOLATION=docker` passed 297/297 tests in `firebreak-sandbox:m15-multi`, reported `isolation.backend=docker`, `stub=true`, `live=false`, `AWAITING_APPROVAL`; clearly labeled as stub (temporary archive).
- **All-models-unavailable safety:** covered by `test_all_models_unavailable_fails_safely_and_preserves_previous_archive` and observed in the real Docker-isolated failure; the previous archive stays intact and failed runs have no `public.json`.
- **Transient flake fixed:** the earlier non-reproduced failure was caused by the wrapper `finished_at` and the workflow `finished_at` disagreeing by one second. `_execute` now uses one completion timestamp for the wrapper, public result, archive, and last-success cache; the test passed 3/3 targeted runs and 23/23 live+static tests.

## Browser, security, and evidence notes

- Headless Chromium review of `/live` (disabled and live-enabled quota-failure paths) was completed earlier this session: desktop and mobile rendered with 0 console/page errors and 0 horizontal overflow; the archived run was labeled “archived history, not a new live run” and “not executed now”.
- V3 walkthrough recorded from the current tree in headless Chromium (9 scenes, 216.32 s): problem replay, three-role architecture/model separation, real diagnosis/repair handoffs, adversarial review retries, G1–G8 gate checks, approval boundary, live judge interface, archived quota-fallback run, and a fresh live run. See `submission/FIREBREAK_VIDEO_SCRIPT_V3.md`; V2 (151.72 s, four-target view) is preserved unchanged.
- No tracked historical results were modified (`git status --short results` shows only untracked new evidence directories). Mission 1–15 evidence remains intact; 304 result JSON files still contain G1–G8 checks; 11 claims remain 8 VERIFIED / 3 intentionally CONTRADICTED; `mission15_multi_repo` VERIFIED with 17 receipts; `results/mission15/integrity_audit.json` ok=true; `cleanroom_result.json` all_ok=true.
- Browser test repair: Playwright's `wait_for_function` failed under the strict CSP (`script-src 'self' 'unsafe-inline'` without `unsafe-eval`); tests were made portable and the actual `web/agentic.html` nested-`el()` text bug was fixed without weakening CSP. All 3 browser tests pass in the 218 non-Docker run.

## Not verified / pending user

- Commit and push the current six-target/live working tree; confirm hosted `Firebreak checks` (including the corrected `action-self-test` job and Gate Certificate verification) and `Publish static judge mirror` succeed, and re-verify the `gh-pages` mirror shows six targets and `/live`.
- Render deployment and post-deployment smoke against a public URL (needs the user's Render account and a server-side Gemini key with quota).
- YouTube upload of the V3 walkthrough (needs the user's Google/YouTube account).
- Canonical GitHub Pages enablement; `https://23092-ctrl.github.io/firebreak/` remains 404 until repository settings change.
- Final Devpost publication and team/eligibility confirmation.
- Independent external reproduction or security audit.
- A successful real-model live run in Docker isolation (Docker path executed tests and failed safely on provider quota/503; only a labeled stub completed end-to-end in Docker).
