# Final Deployment Status

**Date:** 2026-12-30  
**Current status:** product/V2 commit `de42dfb` pushed to https://github.com/23092-ctrl/firebreak (`main`); read-only container smoke verified; `Publish static judge mirror` and all hosted `Firebreak checks` jobs (non-Docker, browser, Docker) green on `de42dfb` (run `52738713799`); static judge mirror refreshed on `gh-pages` and publicly usable via https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. Canonical GitHub Pages is still disabled and no Render/Fly runtime deployment was performed (needs user credentials/account). The genuine 151.72 s V2 walkthrough is public in the repo and shows `/agentic`.

## Available deployment artifacts

- Read-only judge app: `firebreak/judge.py` with `web/*.html`.
- Judge container: `Dockerfile`, base `python:3.14-slim`, pinned `fastapi==0.168.4` and `uvicorn==0.58.0`, non-root `65534:65534`, `/healthz`, `PORT=7860`.
- Deployment configs: `render.yaml` (Render Docker web service, free plan) and `fly.toml` (Fly.io app, TLS, auto-stop/start).
- Deployment guides: `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md` and historical `docs/DEPLOY_PUBLIC_JUDGE.md`; post-deploy smoke script `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
- Local console: `firebreak/server.py`, loopback by default; not intended for public exposure.

## What was actually performed

- The judge portal was previously built and smoke-tested locally with read-only filesystem, dropped capabilities, and no-new-privileges.
- A temporary localhost.run tunnel reached `/healthz` and `/api/traces` earlier on 2026-12-29 but expired; it is not a durable submission URL.
- No Render or Fly deployment was created: no credentials, domain, or deployment authorization was supplied.
- Public repository published at https://github.com/23092-ctrl/firebreak (`main`); product/V2 commit `de42dfb` includes the selector, hardening, portable browser tests, and V2 walkthrough, and a final docs/checksum commit follows. Large vendored `results/**/snapshots/` and `results/**/candidates/` checkouts are excluded via `.gitignore` and from checksums. `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` is regenerated after the final edits and verified with `sha256sum -c`. The genuine V2 walkthrough (`submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`, 151.72 s) is public in the repository.
- GitHub Actions `Firebreak checks` on `de42dfb` passes three jobs (run `52738713799`): 188 non-Docker tests, 3 Playwright/Chromium browser tests, and 23 Docker-marked tests (sandbox image built on the runner). `Publish static judge mirror` succeeds and updates `gh-pages` on each `main` push; the mirror is publicly usable via htmlpreview. `Deploy judge mirror to GitHub Pages` was removed after failing at `actions/configure-pages` because Pages enablement needs repo settings or a token other than `GITHUB_TOKEN`.

## Agentic update smoke verification

The `Dockerfile` includes `web/agentic.html`, the minimal canonical `results/agentic_repair/` artifacts, and `results/agentic_repair_suite/` (with snapshots, candidates, and failed attempt archives excluded via `.dockerignore`). The final image was rebuilt as `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes) and smoked read-only as non-root `65534:65534` under strict Host allowlisting with a non-default `PORT=18080`:

- all 10 page URLs including `/agentic` returned `200`; `/agentic` contains all four selectable targets and per-case evidence;
- `/api/judge` returned 11 allowlisted claims and the wired 4/4 `VERIFIED` agentic suite;
- `/api/agentic-repair` returned `claim.outcome=VERIFIED`, `suite.claim.outcome=VERIFIED`, 12 model calls, `approved=false`, `source_repo_changed=false`;
- `/api/workflow` carried the same 4/4 verified agentic suite;
- `/api/verify?claim=agentic_repair` returned `VERIFIED`; `/api/verify?claim=agentic_suite` returned `VERIFIED` (72 SHA-256 receipts); `/api/verify?claim=agentic_self_approval` returned `CONTRADICTED`;
- `POST /api/judge`, `POST /api/agentic-repair`, and `POST /api/verify?claim=agentic_suite` returned `405`; no `/home/`, `/Users/`, or `C:\\Users` paths appeared;
- the container health check (reading `PORT` dynamically) reported `health=healthy`; smoke script passed all assertions.

`docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` is regenerated after the final doc edits and verified with `sha256sum -c`. Local test gate: 191 non-Docker tests (incl. 3 browser tests) passed and 23 Docker-marked tests passed. Hosted CI on `de42dfb` runs the same 214 tests split into 188 + 3 + 23 and all jobs passed.

## Required smoke checks

1. Build: `docker build -t firebreak-judge:m15 .`
2. Run read-only:
   ```bash
   docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
     --cap-drop ALL --security-opt no-new-privileges:true -p 7860:7860 firebreak-judge:m15
   ```
3. Verify `/healthz`, `/`, `/workflow`, `/mission15`, `/agentic`, `/traces`, `/playground`, `/api/judge`, `/api/agentic-repair`, and `/api/verify?claim=agentic_repair`.
4. Verify `/api/verify?claim=agentic_self_approval` returns `CONTRADICTED`.
5. Verify non-GET methods return `405` and no host-local paths leak in `/api/*`.
6. Inspect running user (`65534:65534`), read-only status, and health.

## Public deployment blockers

- Canonical GitHub Pages is not enabled (repo settings access needed); the static mirror is usable today via htmlpreview over `gh-pages`.
- No Render/Fly hosting credentials or live runtime deployment; deploying needs the user's account and then `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
- Judge portal is read-only and public-safe; the interactive console remains loopback-only.
- Public source repository, repo-hosted V2 video, functional htmlpreview static mirror, and GitHub Actions CI are in place; no live per-request judge runtime yet.
- Before sharing any live URL, run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh [URL]` and confirm secrets, host-local paths, Host allowlisting, rate limiting, and exact claim output.
- The final product/V2 commit is already pushed; Render builds from GitHub `main`.

## Bottom line

The judge is deployable as a read-only local Docker service and the platform configs are prepared. The submission is **not deployed as a live judge runtime**, and no Render/live judge URL should be claimed until an actual deployment is completed and verified. The source repository, V2 walkthrough, and htmlpreview static judge mirror are public; canonical Pages awaits enablement.
