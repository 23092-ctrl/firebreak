# Final Deployment Status

**Date:** 2026-12-31 (UTC)
**Current public state:** product/public commits through `64c6c1ac9dc2e0fe62aefccf82561ace793ac94b` are pushed to https://github.com/23092-ctrl/firebreak (`main`). Hosted CI and `Publish static judge mirror` were green on that prior four-target / 214-test state (`Firebreak checks` run `52738713799`). The current **six-target agentic suite, live bounded run with quota resilience and archived history, per-role model separation, parametrized-node-ID fix, `action.yml` CI fixture and Gate Certificate, and V3 walkthrough are in the uncommitted working tree** (241 tests). Canonical GitHub Pages is still disabled and no Render/Fly runtime deployment was performed (needs user credentials/authorization). The genuine 216.32 s V3 walkthrough is in the repository (`submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4`) and has not been uploaded to YouTube.

## Available deployment artifacts

- Read-only judge app: `firebreak/judge.py`, `firebreak/live_run.py`, `firebreak/model_http.py`, and `web/*.html` (10 pages including `/live`).
- Judge container: `Dockerfile`, base `python:3.14-slim`, pinned `fastapi==0.168.4`, `uvicorn==0.58.0`, `pydantic==2.14.4`, `pytest==9.2.0`, `freezegun==1.5.5`, plus `git`; non-root `65534:65534`, `/healthz`, `PORT=7860`, live mode off by default. Copies the preserved public/case of live run `df2c0b485061` for historical archive display.
- Deployment configs: `render.yaml` (Render Docker web service, free plan) and `fly.toml` (Fly.io app, TLS, auto-stop/start).
- Deployment guide: `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`; post-deploy smoke script: `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh` (now checks `/live` and `/api/live`).
- Local console: `firebreak/server.py`, loopback by default; not intended for public exposure.

## Final local container verification

The final image was built from the current working tree as `firebreak-judge:final-20261231`:

- Image ID / digest: `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b`
- Size: `377,772,320` bytes (379 MB)
- Smoke: `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh http://127.0.0.1:18085` → **PASS**
- Read-only run: `--read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true`, `user=65534:65534`, `CapPrm/CapEff=0`, `NoNewPrivs=1`, `/app` writes denied, health `healthy`.
- Pages: all 10 routes returned `200`, including `/live`.
- APIs: `/api/judge` 11 claims; `/api/agentic-repair` 6/6 verified targets across 4 repos, 20 calls, 2 multi-model targets, 6 `AWAIT_APPROVAL`, 0 approved, 0 source changes; `/api/verify?claim=agentic_suite` VERIFIED with 112 receipts; `agentic_self_approval` CONTRADICTED; `/api/traces` 27 traces / 48 calls / 27 valid chains; `/api/live` disabled/read-only with archived run `df2c0b485061`.
- Read-only POST rejections: `405`; no host-local path in API JSON.
- Live-enabled run (second read-only container, invalid key): `/api/live` `enabled=true`, mode `live-bounded`, archive `df2c0b485061`; non-JSON `415`; cross-origin `403`; a submitted run failed cleanly on `400 API key invalid`; prior archive preserved; 0 key leaks in response or logs.
- Image scan: 0 secret patterns (`AIza…`, `sk-…`, `Bearer …`, key assignments). Two checksummed internal provenance files still contain the build-host path string, identical to the public repository and never served in HTTP responses (smoke path scan passes). Raw model stdout files and unused council/routed manifests are excluded from the image.

## Test and live verification

- Non-Docker: **218 passed, 23 deselected in 153.83 s** (includes 3 browser tests, 19 live-mode tests, and 3 gate-certificate tests).
- Docker-marked: **23 passed, 218 deselected in 597.25 s**.
- Real live run `results/live_runs/df2c0b485061`: started `2026-12-31T07:15:07Z`, finished `07:15:30Z` (23.27 s), 5 calls, 2 real quota-exhausted fallbacks (repair and review fell back to `gemini-3.1-flash-lite`), 0 same-model retries, full suite 36/36, `AWAITING_APPROVAL`, `approved=false`, source unchanged.
- Fresh run during V3 recording `924f4c67c889`: 5 calls, 28.35 s, 2 real quota fallbacks, 36/36, `AWAITING_APPROVAL` (temporary archive, not committed).
- Docker-isolated live attempt on host: baseline/targeted tests ran with `isolation.backend=docker`; real provider 429/503/timeouts exhausted the review fallback chain and the run failed safely with no `public.json` and nothing approved. A Docker-isolated deterministic stub run on `itsdangerous_year_overflow` passed 297/297 tests and reported `isolation.backend=docker`, clearly marked as stub.
- Prior hosted CI green on `64c6c1a` for 214 tests (188 non-Docker, 3 browser, 23 Docker). Current working tree adds the `action-self-test` job; run it after pushing.

## Required deployment steps (user authorization needed)

1. Commit and push the current working tree to `main`. Confirm hosted `Firebreak checks` (including `action-self-test`, certificate verification, and tamper rejection) and `Publish static judge mirror` succeed for the 241-test/six-target state.
2. Re-export/confirm `gh-pages` shows six targets, 20 calls, 1,886 full-suite tests, ten pages, `/live`, and the archived `df2c0b485061` run. Optionally enable GitHub Pages from `gh-pages`; verify https://23092-ctrl.github.io/firebreak/ opens, otherwise omit that URL.
3. On Render (or Fly), deploy the Dockerfile. Set `PORT=7860`, `FIREBREAK_JUDGE_HOST=0.0.0.0`, `FIREBREAK_JUDGE_RATE_LIMIT=120`, and `FIREBREAK_JUDGE_ALLOWED_HOSTS=<assigned hostname>`. For live clicks add `FIREBREAK_LIVE_ENABLED=1` and a server-side `FIREBREAK_LIVE_API_KEY` with reliable quota; optionally set quota/fallback env vars from `docs/LIVE_MODE.md`. The hosted container should keep the default `FIREBREAK_LIVE_TEST_ISOLATION=process` (no Docker socket exposed).
4. Run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://<assigned-hostname>` and confirm **PASS**.
5. Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` to YouTube (unlisted/public), confirm playback, replace `[YOUTUBE_VIDEO_URL]` and `[RENDER_URL]` in `submission/DEVPOST_FINAL_SUBMISSION.md`, and submit before **2026-12-31 15:15 UTC**.

## Public deployment blockers

- No Render/Fly credentials or deployment authorization; live URL does not exist yet.
- Canonical GitHub Pages is not enabled (repository settings access needed); the static mirror is usable today via htmlpreview over `gh-pages`, reflecting the prior four-target state until re-exported.
- No YouTube upload exists; V3 video is repo-hosted only.
- Public `main` (`64c6c1a`) does not contain the six-target/live working tree until committed and pushed.
- No independent security audit, human approval, upstream merge, or production SLA.
