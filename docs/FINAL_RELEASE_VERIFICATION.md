# Final release verification

**Verification date:** 2026-12-31 (UTC)

**Workspace:** isolated candidate `runtime/exp_next` (Gate Bundle plus the public CI fixes; **not committed or pushed**; main index untouched)

**Public `main`:** `7244bf6b1353cd955aecc6a49a57470b35b4ca34` (pushed to https://github.com/23092-ctrl/firebreak). Hosted `Firebreak checks` run `52969897767` passed `non-docker-tests`, `browser-tests`, `action-self-test`, and `docker-tests`. `Publish static judge mirror` run `52969897893` succeeded (`gh-pages` `00238ef566a41ceef99c5d984a2dbbd15ebe9aa9`; build-info source commit `7244bf6`). The Gate Bundle candidate in `runtime/exp_next` is local until explicitly authorized and pushed.

**Environment:** Python 3.12.16 in `.venv`; system Python 3.14.10 with Playwright; Docker 29.10.1; Node v26.14.0; Chromium 158.0.8127.107; Linux.

## Verification matrix (current working tree)

| Check | Command | Result |
|---|---|---|
| Test collection | `.venv/bin/python -m pytest tests --collect-only -q` | **246 tests collected**: 222 non-Docker (including 3 browser, 19 live-mode, 10 action/gate-certificate, and 5 gate-bundle tests) + 24 Docker |
| Non-Docker non-browser tests (local candidate) | `.venv/bin/python -m pytest -q -m "not docker and not browser"` | **219 passed, 27 deselected in 138.98 s** |
| Browser tests (local candidate) | `.venv/bin/python -m pytest -q -m browser tests/test_browser_judge.py` | **3 passed in 41.07 s** |
| Docker-marked tests (local candidate) | `.venv/bin/python -m pytest -q -m docker` | **24 passed, 222 deselected in 651.93 s** |
| Clean Python 3.12 environment | fresh venv, `pip install -e . pytest httpx freezegun==1.5.5`, `pytest -q -m "not docker and not browser"` | **219 passed, 27 deselected in 137.65 s** |
| Gate Bundle sample evidence | `results/gate_bundle_evidence/` | Clean `python3 -I -S` and read-only network-off container both `ok=true`, `replay_checked=true`; tampered bundle `ok=false`; bundle SHA-256 `9e7ea8db...71dbf` |
| Gate Bundle adversarial tests | `.venv/bin/python -m pytest -q tests/test_gate_bundle.py -m "not docker"` | **4 passed in 9.88 s**: bundle emission, standalone `-I -S` verifier with replay, base-dir replay, tampered base/artifact/member/manifest/extra file/tar traversal rejection, forged digest rejection even with rebuilt certificate |
| Gate Bundle clean-container test | `.venv/bin/python -m pytest -q tests/test_gate_bundle.py -m docker` | **1 passed in 6.31 s**: `python:3.14-slim`, `--network none`, `--read-only`, UID 65534, read-only base-dir; `ok=true`, `replay_checked=true` |
| Focused live/static tests after quota/timestamp fixes | `.venv/bin/python -m pytest -q tests/test_static_judge.py tests/test_live_run.py` | **23 passed in 50.15 s** (19 live + 4 static/export) |
| Transient live-test timestamp flake | `.venv/bin/python -m pytest -q tests/test_live_run.py::test_real_runner_live_run_provenance_and_quota_recovery` | **1 passed 3/3 runs** after fixing one shared completion timestamp in `firebreak/live_run.py` |
| Agentic workflow / action gate | included in the 218 non-Docker run | Passed |
| Action, certificate, bundle, and Patch Gate tests | `.venv/bin/python -m pytest -q tests/test_action_gate.py tests/test_gate_bundle.py tests/test_patch_gate.py -m "not docker"` | **24 passed, 1 deselected in 41.03 s**; action emits `gate_certificate.json` and `firebreak-gate-bundle.tar.gz`; standalone `-I -S` verifier replays the patch; tampered evidence fails |
| Static export | `.venv/bin/python scripts/export_static_judge.py --out /tmp/fb-static-scan` | Exit 0; **10 pages**, **13 API JSON**, **11 verify JSON**, **27 trace JSON**, plus `build-info.json`; **63 files total** |
| Static site privacy scan | regex scan of exported site | 0 secret/key/host-path/temp-path hits; `/api/live.json` is disabled/read-only with the archived `df2c0b485061` run |
| Python compile | `.venv/bin/python -m compileall -q firebreak tests scripts` | Passed |
| Whitespace check | `git diff --check` | Passed (no output) |
| Container build | `docker build -t firebreak-judge:final-20261231 .` | Built from current tree; image ID `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b`, size **377,772,320 bytes** (379 MB) |
| Container smoke (read-only) | `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh http://127.0.0.1:18085` | **PASS**: 10 pages, 11 claims, 6/6 verified agentic suite, 27 traces, archived live run present, POST 405, no host-path leaks |
| Container security | `docker inspect` + `docker exec` | `user=65534:65534`, `read_only=true`, `cap_drop=[ALL]`, `security-opt=no-new-privileges:true`, `CapPrm/CapEff=0`, `NoNewPrivs=1`, `/app` write denied, `/tmp` tmpfs only |
| Container live-enabled smoke | second read-only container with invalid key, `FIREBREAK_LIVE_ENABLED=1` | `/api/live` `enabled=true`, mode `live-bounded`, archive `df2c0b485061`; non-JSON `415`, cross-origin `403`, run `7fbf61c1ee43` failed cleanly on `400 API key invalid`; prior archive preserved; 0 key leaks in response or logs |
| Image secret/host-path scan | offline `docker run --network none` grep over `/app` | 0 secret patterns (`AIza…` key, `sk-…`, `Bearer …`, key assignments); host path remains only in two checksummed internal provenance files (`results/mission12_big_pickle_trial/opencode_model_provenance.json`, `results/run8/manifest.json`), which are identical to the public repository and are not served in any HTTP response (smoke path scan passes) |
| Checksums | `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` | Regenerated after final candidate edits and verified (1,576 entries OK) |
| Hosted CI on `7244bf6` | GitHub Actions run `52969897767` | **success** for `non-docker-tests`, `browser-tests`, `action-self-test`, and `docker-tests`; the action self-test passed step 7 after the separate-step summary fix |
| Static mirror on `7244bf6` | GitHub Actions run `52969897893` | **success**; `gh-pages` `00238ef566a41ceef99c5d984a2dbbd15ebe9aa9`; build-info source commit `7244bf6`; raw `api/agentic-repair.json` HTTP 200 (115,376 bytes, valid JSON) |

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

- Review and authorize commit/push of the isolated Gate Bundle candidate; then confirm hosted `Firebreak checks` succeeds with Gate Bundle generation, SHA-256, standalone verification, and tamper rejection, and re-verify the `gh-pages` mirror. Public `main` `7244bf6` already has green hosted CI.
- Render deployment and post-deployment smoke against a public URL (needs the user's Render account and a server-side Gemini key with quota).
- YouTube upload of the V3 walkthrough (needs the user's Google/YouTube account).
- Canonical GitHub Pages enablement; `https://23092-ctrl.github.io/firebreak/` remains 404 until repository settings change.
- Final Devpost publication and team/eligibility confirmation.
- Independent external reproduction or security audit.
- A successful real-model live run in Docker isolation (Docker path executed tests and failed safely on provider quota/503; only a labeled stub completed end-to-end in Docker).
