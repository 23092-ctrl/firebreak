# Final Deployment Status

**Date:** 2026-12-30  
**Current status:** final local workspace and read-only container smoke verified; public source repository at https://github.com/23092-ctrl/firebreak (`main` at `5bee2e8`); GitHub Actions green on `5bee2e8` for both test jobs; static judge mirror published to `gh-pages`; final local edits remain uncommitted; no durable public judge URL is live because GitHub Pages is not enabled and no Render/Fly deployment was performed.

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
- Public repository published at https://github.com/23092-ctrl/firebreak (`main`); commits through `2b7e079` include publication, CI fixes, and static judge export. Large vendored `results/**/snapshots/` and `results/**/candidates/` checkouts are excluded via `.gitignore` and from checksums. `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` was refreshed after the final edits and verified from a fresh clone. The walkthrough video is public in the repository.
- GitHub Actions `Firebreak checks` passes on hosted runners in two jobs: 177 non-Docker tests and 23 Docker-marked tests (sandbox image built on the runner). `Publish static judge mirror` passes and updates `gh-pages` on each `main` push. `Deploy judge mirror to GitHub Pages` was removed after failing at `actions/configure-pages` because Pages enablement needs repo settings or a token other than `GITHUB_TOKEN`.

## Agentic update smoke verification

The `Dockerfile` includes `web/agentic.html`, the minimal canonical `results/agentic_repair/` artifacts, and `results/agentic_repair_suite/` (with snapshots, candidates, and failed attempt archives excluded via `.dockerignore`). The final image was rebuilt as `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes) and smoked read-only as non-root `65534:65534` under strict Host allowlisting with a non-default `PORT=18080`:

- all 10 page URLs including `/agentic` returned `200`; `/agentic` contains all four selectable targets and per-case evidence;
- `/api/judge` returned 11 allowlisted claims and the wired 4/4 `VERIFIED` agentic suite;
- `/api/agentic-repair` returned `claim.outcome=VERIFIED`, `suite.claim.outcome=VERIFIED`, 12 model calls, `approved=false`, `source_repo_changed=false`;
- `/api/workflow` carried the same 4/4 verified agentic suite;
- `/api/verify?claim=agentic_repair` returned `VERIFIED`; `/api/verify?claim=agentic_suite` returned `VERIFIED` (72 SHA-256 receipts); `/api/verify?claim=agentic_self_approval` returned `CONTRADICTED`;
- `POST /api/judge`, `POST /api/agentic-repair`, and `POST /api/verify?claim=agentic_suite` returned `405`; no `/home/`, `/Users/`, or `C:\\Users` paths appeared;
- the container health check (reading `PORT` dynamically) reported `health=healthy`; smoke script passed all assertions.

`docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` is regenerated after the final doc edits and verified with `sha256sum -c`. Final local test gate: 191 non-Docker tests (incl. 3 browser tests) passed and 23 Docker-marked tests passed. Public `5bee2e8` CI remains 200 tests (177 + 23).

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

- No durable live URL yet: the static mirror is on `gh-pages`, but GitHub Pages is not enabled; enabling it requires repo settings access or a token other than `GITHUB_TOKEN`.
- No Render/Fly hosting credentials or written deployment authorization for a live runtime.
- Judge portal is read-only and public-safe; the interactive console remains loopback-only.
- Public source repository, repo-hosted video, and green GitHub Actions CI are in place; static mirror only, no live per-request judge URL.
- Before sharing any live URL, run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh [URL]` and confirm secrets, host-local paths, Host allowlisting, rate limiting, and exact claim output.
- Commit and push the final workspace first; Render builds from GitHub, not from this local working tree.

## Bottom line

The judge is deployable as a read-only local Docker service and the platform configs are prepared. The submission is **not deployed as a judge service**, and no public judge URL should be claimed until an actual deployment is completed and verified. The source repository and walkthrough video are public on GitHub.
