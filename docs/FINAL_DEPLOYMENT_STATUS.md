# Final Deployment Status

**Date:** 2026-12-29  
**Current status:** local/trusted deployment ready; public source repository published at https://github.com/23092-ctrl/firebreak (`main`); no durable public judge deployment exists.

## Available deployment artifacts

- Read-only judge app: `firebreak/judge.py` with `web/*.html`.
- Judge container: `Dockerfile`, base `python:3.14-slim`, pinned `fastapi==0.168.4` and `uvicorn==0.58.0`, non-root `65534:65534`, `/healthz`, `PORT=7860`.
- Deployment configs: `render.yaml` (Render Docker web service, free plan) and `fly.toml` (Fly.io app, TLS, auto-stop/start).
- Deployment guide: `docs/DEPLOY_PUBLIC_JUDGE.md`.
- Local console: `firebreak/server.py`, loopback by default; not intended for public exposure.

## What was actually performed

- The judge portal was previously built and smoke-tested locally with read-only filesystem, dropped capabilities, and no-new-privileges.
- A temporary localhost.run tunnel reached `/healthz` and `/api/traces` earlier on 2026-12-29 but expired; it is not a durable submission URL.
- No Render or Fly deployment was created: no credentials, domain, or deployment authorization was supplied.
- Public repository published at https://github.com/23092-ctrl/firebreak (`main`); initial public commits `83f86a9`, `a6c0517`, and `0c3c42e` plus this docs/checksum update. Large vendored `results/**/snapshots/` and `results/**/candidates/` checkouts are excluded via `.gitignore` and from checksums. A fresh clone verified `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` (1,153 files). The walkthrough video is public in the repository.

## Agentic update smoke verification

The `Dockerfile` includes `web/agentic.html`, the minimal canonical `results/agentic_repair/` artifacts, and `results/agentic_repair_suite/` (with snapshots, candidates, and failed attempt archives excluded via `.dockerignore`). The image was rebuilt as `sha256:2aff0c0129ec193a60ea05321e434a4fe4febea4d7cffb8daae7c752660f349d` (210,078,480 bytes) and smoked read-only as non-root `65534:65534`:

- all 10 pages including `/agentic` returned `200`;
- `/api/judge` returned 11 allowlisted claims and the wired 4/4 `VERIFIED` agentic suite;
- `/api/agentic-repair` returned `claim.outcome=VERIFIED`, `suite.claim.outcome=VERIFIED`, 12 model calls, `approved=false`, `source_repo_changed=false`;
- `/api/workflow` carried the same 4/4 verified agentic suite;
- `/api/verify?claim=agentic_repair` returned `VERIFIED`; `/api/verify?claim=agentic_suite` returned `VERIFIED` (72 SHA-256 receipts); `/api/verify?claim=agentic_self_approval` returned `CONTRADICTED`;
- `POST /api/agentic-repair`, `POST /api/verify?claim=agentic_suite`, and `POST /agentic` returned `405`; no `/home/` paths appeared;
- the container reported `health=healthy`.

`docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` is regenerated and verified with `sha256sum -c` after the final doc edits.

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

- No hosting credentials or written deployment authorization.
- No durable URL, TLS termination, or production access controls around a multi-user console.
- Judge portal is read-only and public-safe; the interactive console remains loopback-only.
- Public repository and hosted-video requirements are not satisfied.
- The final deployment must be checked for secrets, host-local paths, rate limiting, and exact claim output before sharing.

## Bottom line

The judge is deployable as a read-only local Docker service and the platform configs are prepared. The submission is **not deployed as a judge service**, and no public judge URL should be claimed until an actual deployment is completed and verified. The source repository and walkthrough video are public on GitHub.
