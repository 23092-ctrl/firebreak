# Deploy the Read-Only Judge Portal to a Live HTTPS URL (~2 minutes)

**Status:** public source repo at https://github.com/23092-ctrl/firebreak (`main` at `64c6c1a`, prior four-target state); the current six-target agentic suite, live bounded run, and V3 video are **uncommitted**. Configs ready (`render.yaml`, `fly.toml`, `Dockerfile`); a static judge mirror is exported and force-pushed to `gh-pages` on every `main` push and is **publicly usable via htmlpreview**: https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. Canonical GitHub Pages (https://23092-ctrl.github.io/firebreak/) is still disabled in repo settings, and no Render/Fly live runtime was deployed (no credentials supplied). A temporary localhost.run tunnel expired, and the prior `firebreak-judge.onrender.com/healthz` probe returned `404` (no service).

`firebreak-judge` is safe for public hosting because it is isolated from the local privileged console:
- GET/HEAD only by default (`POST`/`PUT`/`PATCH`/`DELETE` return `405`); enabling live mode adds only `POST /api/live/run` plus `GET /api/live/run/{id}`
- Read-only mode has zero secrets, API keys, Docker socket, or model clients; live mode requires server-side `FIREBREAK_LIVE_API_KEY`, which is never sent to the browser or logs
- Non-root (`USER 65534:65534`), works with `--read-only` root filesystem
- Rate-limited (`/api/*`, default 120 rpm/IP) with strict CSP & security headers; live mode adds per-IP and daily caps
- Serves `/`, `/playground`, `/traces`, `/workflow`, `/mission15`, `/agentic`, `/compare`, `/ai-repair`, `/repo-guard`, `/live`, `/healthz`
- `/healthz` bypasses `FIREBREAK_JUDGE_ALLOWED_HOSTS` so Docker/platform health checks with an internal `Host` still pass; every other page and API enforces the allowlist.

## Option 0 — GitHub Pages static mirror (already published; one click to enable)

The workflow `.github/workflows/publish-static-judge.yml` exports `site/` and pushes it to the `gh-pages` branch. It already works through htmlpreview using the URL above. To serve the canonical Pages URL:

1. Open https://github.com/23092-ctrl/firebreak/settings/pages.
2. Under **Build and deployment → Source**, choose **Deploy from a branch**.
3. Select branch **`gh-pages`** and folder **`/ (root)`**, then **Save**.
4. Wait ~1 minute, then verify https://23092-ctrl.github.io/firebreak/.

```bash
curl -sf -o /dev/null -w '%{http_code}\n' https://23092-ctrl.github.io/firebreak/
curl -sf https://23092-ctrl.github.io/firebreak/api/verify/agentic_suite.json | head -c 200
```

**Honest limitation:** this is a read-only static mirror. API and claim-verification JSON are recomputed at export time on each `main` push, not per request; the local/Docker judge recomputes per request. Use Render/Fly if a live runtime is required.

## Option A — Render (zero CLI required)

1. Push the repository to GitHub (after reviewing what to commit).
2. In Render: **New → Blueprint**, select the repo (`render.yaml` is auto-detected).
3. Wait ~90 s. Set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to your assigned `*.onrender.com` hostname.
4. Verify:
   ```bash
   curl -sf https://<your-app>.onrender.com/healthz
   curl -sf 'https://<your-app>.onrender.com/api/verify?claim=mission15_multi_repo' | head -c 200
   curl -sf 'https://<your-app>.onrender.com/api/verify?claim=agentic_repair' | head -c 200
   curl -sf https://<your-app>.onrender.com/api/agentic-repair | head -c 200
   curl -sf https://<your-app>.onrender.com/api/traces | head -c 200
   curl -sf https://<your-app>.onrender.com/api/live | head -c 300
   curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<your-app>.onrender.com/api/mission15  # 405
   # Or run the full script: deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://<your-app>.onrender.com
   ```

## Option B — Fly.io

```bash
flyctl auth login
flyctl launch --copy-config --no-deploy   # uses fly.toml (rename app if taken)
flyctl deploy
flyctl secrets set FIREBREAK_JUDGE_ALLOWED_HOSTS=<your-app>.fly.dev
```

## Option C — Hugging Face Spaces (Docker)

Create a Docker Space with `app_port: 7860` pointing to this repo's `Dockerfile`.

> **Do not deploy `firebreak.server`.** Only `firebreak.judge` (`Dockerfile`) is designed for public exposure.

## Verification after deployment

```bash
curl -sf https://<your-app>/healthz
curl -sf https://<your-app>/api/traces | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["count"], sum(t["model_calls"] for t in d["traces"]), sum(t["chain"]["ok"] for t in d["traces"]))'
# expected after current tree: 27 traces, 48 calls, 27 verified chains
curl -sf https://<your-app>/api/trace/routed-slow_dependency-300 | head -c 300
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<your-app>/api/traces   # 405
```

A tunnel is acceptable only as a disclosed temporary demo; it is machine-dependent and can expire. For the Jan 1–8 judging window use Render/Fly with an explicit `FIREBREAK_JUDGE_ALLOWED_HOSTS` value.
