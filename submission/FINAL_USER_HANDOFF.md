# Firebreak — final user handoff

**Date:** 2026-12-31 (UTC)
**Submission deadline:** 2026-12-31 15:15 UTC (20:45 IST)
**Working tree:** uncommitted six-target agentic suite + live bounded run + portable Gate Certificate + documentation (**241 tests**).
**Public `main`:** `64c6c1ac9dc2e0fe62aefccf82561ace793ac94b` (prior four-target / 214-test state).
**No commit, push, deploy, upload, or Devpost submission was performed by this session.**

## What is verified and ready

- Non-Docker tests: **218 passed, 23 deselected in 153.83 s** (includes 3 Playwright/Chromium browser tests, 19 live-mode tests, and 3 gate-certificate tests).
- Docker-marked tests: **23 passed, 218 deselected in 597.25 s**.
- Portable Gate Certificate: action writes `gate_certificate.json`; `scripts/verify_gate.py <path>` or `firebreak-verify-gate <path>` verifies it offline. Tests cover valid output, tampered artifact rejection, tampered incident database rejection, and workflow output usage. The workflow's stale `gate_result.json` check was fixed to use the action artifact output.
- Final judge image built from this tree: `firebreak-judge:final-20261231`, digest `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b`, **377,772,320 bytes**.
- Read-only container smoke passed (`deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`): 10 pages including `/live`, 11 claims, 6/6 agentic targets (20 calls, 112 receipts), 27 traces, archived live run `df2c0b485061`, POST `405`, host-path scan clean. Container: non-root `65534:65534`, read-only `/app`, caps dropped, `no-new-privileges`, health `healthy`.
- Live-enabled container smoke passed with invalid key: `/api/live` enabled, archive `df2c0b485061` preserved, non-JSON `415`, cross-origin `403`, run failed cleanly on `400 API key invalid`, 0 key leaks.
- Real fresh live run `results/live_runs/df2c0b485061`: 2026-12-31T07:15:07Z → 07:15:30Z (23.27 s), 5 calls, 2 real quota-exhausted fallbacks, 0 same-model retries, full suite 36/36, `AWAITING_APPROVAL`, `approved=false`, source unchanged.
- Docker-isolated live tests option implemented and verified: a labeled deterministic stub run on `itsdangerous_year_overflow` passed 297/297 in `firebreak-sandbox:m15-multi` with `isolation.backend=docker`; a real Docker-isolated attempt ran baseline/targeted tests in Docker but hit real provider 429/503/timeouts and failed safely with nothing approved and no `public.json`.
- V3 walkthrough: `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` — 216.32 s, H.264 1440×900 25 fps, AAC stereo, English `.srt` sidecar, poster `.png`; real headless Chromium capture with synthetic narration; shows six-target `/agentic`, G1–G8 gate, approval boundary, archived historical live run with quota fallbacks, and a fresh live run. V2 (151.72 s) and the 120.16 s fallback are preserved unchanged.
- Mission 1–15 and G1–G8 evidence intact; no tracked historical result files were modified.

## Exact remaining user actions (in order)

### 1. Commit and push the current tree

```bash
cd /home/cheikh/projects/firebreak
git status --short
git add -A
git commit -m "Add six-target agentic suite, bounded live run, quota resilience, and V3 walkthrough"
git push origin main
```

This adds large untracked evidence directories under `results/agentic_repair_suite/`, `results/agentic_repair_suite_attempts/`, `results/agentic_targets/`, `results/live_runs/`, and `results/live_targets/`. Confirm they are included; no single file is near GitHub's 100 MB limit.

After the push, verify on GitHub Actions that `Firebreak checks` passes all jobs (non-Docker, browser, `action-self-test`, Docker) and that `Publish static judge mirror` refreshes `gh-pages` with six targets, ten pages, `/live`, and the archived live run.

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
.venv/bin/python -m pytest -q -m "not docker"   # 218 passed, 23 deselected in 153.83 s
.venv/bin/python -m pytest -q -m docker         # 23 passed, 218 deselected
docker build -t firebreak-judge:final-20261231 .
deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh http://127.0.0.1:18085
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```
