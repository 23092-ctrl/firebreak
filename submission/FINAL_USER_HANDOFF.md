# Firebreak — final user handoff

**Date:** 2026-12-31 (UTC)
**Submission deadline:** 2026-12-31 15:15 UTC (20:45 IST)
**Local candidate:** `runtime/exp_next` (ignored copy; **not committed or pushed**): portable Gate Bundle + standalone replay verifier + updated docs and evidence (**246 tests**); public `main` already includes the six-target suite, live run, and CI fixes.
**Public `main`:** `7244bf6b1353cd955aecc6a49a57470b35b4ca34`. Hosted `Firebreak checks` run `52969897767` passed all four jobs; `Publish static judge mirror` succeeded (`gh-pages` `00238ef5`; build-info source commit `7244bf6`).
**Protection:** main Git index, staged release, `runtime/release_baseline_20261231/`, and `runtime/release_candidate_20261231/` were not modified. No commit, push, deploy, upload, or Devpost submission was performed for the candidate.

## What is verified and ready

- Non-browser non-Docker tests: **219 passed, 27 deselected in 138.98 s**.
- Browser tests: **3 passed in 41.07 s**.
- Docker-marked tests: **24 passed, 222 deselected in 651.93 s** (includes one `python:3.14-slim` network-off read-only clean-container Gate Bundle test).
- Fresh Python 3.12 environment non-browser non-Docker tests: **219 passed, 27 deselected in 137.65 s**.
- Portable Gate Certificate and Gate Bundle: action writes `gate_certificate.json` and `firebreak-gate-bundle.tar.gz` and exposes `bundle`/`bundle_sha256`. The bundle contains the certificate, artifact, incident databases, manifest, and a stdlib-only `verify_gate.py`. Clean `python3 -I -S` verification and read-only container verification both pass with `ok=true` and `replay_checked=true`; tampering and forged patched digests fail. Evidence is in `results/gate_bundle_evidence/`. The verifier does not rerun tests, digitally sign the bundle, or approve a patch.
- Prior judge image (not rebuilt for the Gate Bundle candidate): `firebreak-judge:final-20261231`, digest `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b`, **377,772,320 bytes**.
- Read-only container smoke passed (`deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`): 10 pages including `/live`, 11 claims, 6/6 agentic targets (20 calls, 112 receipts), 27 traces, archived live run `df2c0b485061`, POST `405`, host-path scan clean. Container: non-root `65534:65534`, read-only `/app`, caps dropped, `no-new-privileges`, health `healthy`.
- Live-enabled container smoke passed with invalid key: `/api/live` enabled, archive `df2c0b485061` preserved, non-JSON `415`, cross-origin `403`, run failed cleanly on `400 API key invalid`, 0 key leaks.
- Real fresh live run `results/live_runs/df2c0b485061`: 2026-12-31T07:15:07Z → 07:15:30Z (23.27 s), 5 calls, 2 real quota-exhausted fallbacks, 0 same-model retries, full suite 36/36, `AWAITING_APPROVAL`, `approved=false`, source unchanged.
- Docker-isolated live tests option implemented and verified: a labeled deterministic stub run on `itsdangerous_year_overflow` passed 297/297 in `firebreak-sandbox:m15-multi` with `isolation.backend=docker`; a real Docker-isolated attempt ran baseline/targeted tests in Docker but hit real provider 429/503/timeouts and failed safely with nothing approved and no `public.json`.
- V3 walkthrough: `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` — 216.32 s, H.264 1440×900 25 fps, AAC stereo, English `.srt` sidecar, poster `.png`; real headless Chromium capture with synthetic narration; shows six-target `/agentic`, G1–G8 gate, approval boundary, archived historical live run with quota fallbacks, and a fresh live run. V2 (151.72 s) and the 120.16 s fallback are preserved unchanged.
- Mission 1–15 and G1–G8 evidence intact; no tracked historical result files were modified.

## Exact remaining user actions (in order)

### 1. Review, commit, and push the local candidate (needs explicit authorization)

The Gate Bundle candidate is in ignored `runtime/exp_next`; the main tree/index and release backups are untouched. Review the changed and new files against `7244bf6`, copy only the reviewed candidate files into the main tree, run checksums and tests, then commit and push **without amend, rebase, or force-push**. Do not overwrite `runtime/release_baseline_20261231/`, `runtime/release_candidate_20261231/`, or `runtime/release_gate_bundle_candidate_20261231/`.

After the push, verify on GitHub Actions that `Firebreak checks` passes all four jobs (non-Docker, browser, `action-self-test`, Docker) and that `Publish static judge mirror` refreshes `gh-pages`. Re-verify `gh-pages` shows six targets, ten pages, `/live`, and the archived live run.

### 2. Deploy the read-only judge on Render (needs your Render account)

Follow `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`. Settings:

- Dockerfile: `./Dockerfile`; health check path: `/healthz`.
- Env: `PORT=7860`, `FIREBREAK_JUDGE_HOST=0.0.0.0`, `FIREBREAK_JUDGE_RATE_LIMIT=120`, `FIREBREAK_JUDGE_ALLOWED_HOSTS=<exact assigned hostname>`.
- For live judge clicks: `FIREBREAK_LIVE_ENABLED=1` and server-side `FIREBREAK_LIVE_API_KEY=<Gemini key with reliable quota>` (never put the key in the repo or browser). Optional: `FIREBREAK_LIVE_DAILY_RUNS`, `FIREBREAK_LIVE_RUNS_PER_IP_HOUR`, `FIREBREAK_LIVE_MODEL_FALLBACKS`, `FIREBREAK_LIVE_RETRIES_PER_MODEL`, `FIREBREAK_LIVE_RETRY_MAX_WAIT`. Keep `FIREBREAK_LIVE_TEST_ISOLATION=process` on the hosted container (no Docker socket).
- Free-tier keys are small and variable. The page and archive handle quota failures safely; a paid/higher-quota key improves live reliability.

Verify:

```bash
deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://<assigned-hostname>
```

Expected final line: `PASS: deployed Firebreak judge smoke test`. If live mode is enabled, confirm `/live` shows live enabled and open `/api/live` to check the archived run.

### 3. Optional: enable canonical GitHub Pages

In repository settings, enable Pages from the `gh-pages` branch. Verify `https://23092-ctrl.github.io/firebreak/` opens; otherwise omit that URL from Devpost. The htmlpreview mirror works today for the prior public state and will reflect the six-target/live export after the push.

### 4. Upload the V3 video to YouTube

1. Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s).
2. Use `submission/FIREBREAK_FINAL_WALKTHROUGH_V3_POSTER.png` as the thumbnail.
3. Add the description/chapters from `submission/FIREBREAK_VIDEO_DESCRIPTION_V3.md` and `submission/FIREBREAK_VIDEO_CHAPTERS_V3.md`.
4. Paste the public/unlisted URL into `[YOUTUBE_VIDEO_URL]` in `submission/DEVPOST_FINAL_SUBMISSION.md`.

### 5. Submit on Devpost

1. Use `submission/DEVPOST_FINAL_SUBMISSION.md`.
2. Replace `[RENDER_URL]` and `[YOUTUBE_VIDEO_URL]`; remove any optional URL that is not live.
3. Use the V3 poster first in the image order.
4. Keep all honesty disclosures: preserved evidence vs live runs vs deterministic stub; process-isolated live tests by default; one provider for live model calls; four agentic targets share one model and two use distinct per-model roles through one OpenCode harness; no human approval, merge, audit, or production SLA.
5. Submit before **2026-12-31 15:15 UTC**.

## Honest gaps that remain

- No deployed Render URL, canonical Pages URL, YouTube URL, or Devpost entry exists yet.
- No second independent model provider for live role calls; live mode uses Google Gemini over HTTPS.
- No successful real-model Docker-isolated live run is claimed (Docker path verified with a labeled stub, and with a real run that failed safely on provider quota/503).
- Live test isolation in the hosted image defaults to process isolation (weaker than Docker); the page discloses this next to every result.
- No independent security audit, third-party reproduction, human approval, upstream merge, or production telemetry.
- Two internal checksummed provenance files in the image still contain the build-host path string (same as the public repository); they are not served over HTTP.

## Last verified commands

```bash
# Run inside runtime/exp_next
PYTHONPATH=. ../../.venv/bin/python -m pytest -q -m "not docker and not browser"   # 219 passed, 27 deselected in 138.98 s
PYTHONPATH=. ../../.venv/bin/python -m pytest -q -m browser                        # 3 passed in 41.07 s
PYTHONPATH=. ../../.venv/bin/python -m pytest -q -m docker                         # 24 passed, 222 deselected in 651.93 s
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```
