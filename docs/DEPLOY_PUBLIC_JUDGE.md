# Deploy the Read-Only Judge Portal to a Live HTTPS URL (~2 minutes)

**Status:** public source repo published at https://github.com/23092-ctrl/firebreak (`main`); configs ready (`render.yaml`, `fly.toml`, `Dockerfile`). **No durable judge deployment yet** — requires your hosting account/credentials/authorization. A temporary localhost.run tunnel (`https://4dcc839b9abaef.app.lhr.life`) was externally verified earlier on 2026-12-29 (`/healthz` 200, `/api/traces` 27 traces / 48 calls / 27 verified chains) and later expired; it is not a durable URL.

`firebreak-judge` is safe for public hosting because it is completely isolated from the local privileged console:
- GET/HEAD only (`POST`/`PUT`/`PATCH`/`DELETE` return `405`)
- Zero secrets, zero API keys, zero Docker socket, zero model clients
- Non-root (`USER 65534:65534`), works with `--read-only` root filesystem
- Rate-limited (`/api/*`, default 120 rpm/IP) with strict CSP & security headers
- Serves `/`, `/playground`, `/traces`, `/workflow`, `/mission15`, `/agentic`, `/compare`, `/ai-repair`, `/repo-guard`, `/healthz`
- `/healthz` bypasses `FIREBREAK_JUDGE_ALLOWED_HOSTS` so Docker/platform health checks with an internal `Host` still pass; every other page and API enforces the allowlist.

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
   curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<your-app>.onrender.com/api/mission15  # 405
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
