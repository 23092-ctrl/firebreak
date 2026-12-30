# Render final deployment guide — read-only Firebreak Judge Portal

**Deploy only `firebreak-judge` (the read-only Judge Portal). Never deploy the privileged local console (`firebreak.server`) or expose a Docker socket.**

The Render Blueprint is `render.yaml`; the container is built from `Dockerfile`. The service has no mutating routes, no secrets, no model client, and no Docker access. Write methods return `405`.

> **Critical:** Render deploys from the GitHub branch you select. The final workspace and V2 walkthrough are already pushed to `main` (`de42dfb` plus the final docs/checksum commit). Confirm `Firebreak checks` passes on the latest commit and that Render rebuilt it. Deploying an older commit such as `5bee2e8` would show the older `/agentic` page and fail the post-deployment smoke assertions for the four-target selector.

## 1. Configuration summary

| Setting | Value |
|---|---|
| Service type | Web Service, Docker runtime |
| Blueprint file | `render.yaml` |
| Dockerfile | `./Dockerfile` |
| Plan | Free (cold starts and spin-down are expected; not a production SLA) |
| Health check path | `/healthz` |
| Listen host | `0.0.0.0` (`FIREBREAK_JUDGE_HOST`) |
| Port | `7860` (`PORT`; Dockerfile health check now reads `PORT` dynamically) |
| Rate limit | `FIREBREAK_JUDGE_RATE_LIMIT=120` requests/minute per client IP |
| Host allowlist | `FIREBREAK_JUDGE_ALLOWED_HOSTS` — set to the assigned Render hostname after first deploy |
| Runtime user | UID/GID `65534:65534` (non-root) |
| Local container hardening | `--read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true` |
| Secrets | None needed; do not add Render/GitHub/OpenCode secrets to this service |

`FIREBREAK_JUDGE_ALLOWED_HOSTS` unset or `*` disables Host allowlisting. `/healthz` explicitly bypasses the allowlist so platform health probes still succeed. If you set the variable to the wrong hostname, normal pages return `400`; fix the value or temporarily clear it in the Render dashboard and redeploy.

## 2. Preconditions

1. Latest final workspace pushed to `main` (done for `de42dfb` plus docs commit); confirm `Firebreak checks` green on the latest commit.
2. A Render account with access to the GitHub repository.
3. No local uncommitted changes left behind — for example, run:

```bash
git status
.venv/bin/python -m pytest -q -m "not docker"
.venv/bin/python -m pytest -q -m docker
```

4. If you also enabled GitHub Pages, verify `https://23092-ctrl.github.io/firebreak/` separately; Pages serves the static mirror, while Render serves the live read-only Judge Portal with per-request recomputation.

## 3. Deploy with the Render Blueprint

1. In Render: **New + → Blueprint**.
2. Connect the GitHub repository `23092-ctrl/firebreak` and select branch `main`.
3. Accept `render.yaml`; the service name will be `firebreak-judge` (Render may append a suffix if the name is taken).
4. Create the service and wait for the Docker build and deploy to finish.
5. Copy the assigned public URL from the Render dashboard, for example `https://firebreak-judge.onrender.com` (the exact hostname may include a suffix).

Manual service setup alternative (if not using Blueprint): **New + → Web Service**, Docker runtime, root directory empty, Dockerfile path `./Dockerfile`, health check path `/healthz`, and set:

- `PORT=7860`
- `FIREBREAK_JUDGE_HOST=0.0.0.0`
- `FIREBREAK_JUDGE_RATE_LIMIT=120`

## 4. Set the Host allowlist

After you know the assigned hostname, add an environment variable in Render:

- Key: `FIREBREAK_JUDGE_ALLOWED_HOSTS`
- Value: the exact hostname from the public URL, without `https://` or trailing slash, for example `firebreak-judge.onrender.com`
- If you attach a custom domain, include all accepted hostnames comma-separated, e.g. `firebreak-judge.onrender.com,judge.example.com`

Save and redeploy (Render restarts with the new env var). Verify the public base URL still opens; if it returns `400`, compare the hostname in your browser URL with the value exactly.

## 5. Post-deployment smoke test

From the repository root:

```bash
deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://YOUR-ASSIGNED-HOSTNAME.onrender.com
```

The script is read-only and checks:

- `/healthz` returns `{"ok":true,"mode":"read-only"}`;
- all 9 judge pages plus `/judge` return `200` and contain expected content;
- `/api/judge` exposes exactly the 11 allowlisted claims;
- `agentic_repair` and `agentic_suite` are `VERIFIED`; `agentic_self_approval` is `CONTRADICTED`;
- the agentic suite shows 4/4 targets across 3 repositories, 12 role calls, `AWAIT_APPROVAL`, `approved=false`, and no source changes;
- each of the four target cases exposes diagnosis, accepted review, patch text, gate checks, and three role calls;
- `/traces` reports 27 traces, 48 model calls, and 27 valid hash chains;
- `/api/mission15` reports zero approvals and zero source changes;
- `POST` to API paths returns `405`;
- API JSON contains no `/home/`, `/Users/`, or `C:\Users` host-local paths.

If the free instance is asleep, the first request can take tens of seconds; retry the smoke script once after the dashboard shows the service live. Do not weaken the test to make it pass.

## 6. Manual verification commands

```bash
BASE=https://YOUR-ASSIGNED-HOSTNAME.onrender.com

curl -fsS "$BASE/healthz"
curl -fsS "$BASE/api/judge" | python3 -m json.tool | head -40
curl -fsS "$BASE/api/agentic-repair" | python3 -m json.tool | head -80
curl -fsS "$BASE/api/traces" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["count"], sum(t.get("model_calls",0) for t in d["traces"]), sum(1 for t in d["traces"] if t.get("chain",{}).get("ok")))'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/api/judge"   # expect 405
```

Open in a browser: `/`, `/workflow`, `/mission15`, `/agentic`, `/playground`, `/traces`, `/ai-repair`, `/repo-guard`, `/compare`. On `/agentic`, click each of the four targets and confirm the selected case, patch, gate checks, and three calls update.

## 7. Failure diagnosis

| Symptom | Likely cause | Action |
|---|---|---|
| Build fails at `COPY results/...` | Branch does not contain required evidence files or `.dockerignore` excluded them | Confirm commit matches workspace; check Render build log; verify `Dockerfile` build locally: `docker build -t firebreak-judge:m15 .` |
| Deploy hangs or crashes | App not listening on expected port/host | Confirm `PORT=7860` and `FIREBREAK_JUDGE_HOST=0.0.0.0`; test image locally with `-p 7860:7860` and inspect logs |
| Render health check fails | `/healthz` not reachable on bound port | Check container logs; run `docker run --rm -p 7860:7860 firebreak-judge:m15` then `curl http://127.0.0.1:7860/healthz` |
| Pages return `400` but `/healthz` is `200` | `FIREBREAK_JUDGE_ALLOWED_HOSTS` does not match the browser hostname | Correct the env var to the exact Render/custom hostname and redeploy, or temporarily clear it |
| First request slow/502 | Free instance cold start | Wait and retry; check Render events/logs |
| `429` responses | More than 120 API requests/minute from one client IP | Wait for the window or raise `FIREBREAK_JUDGE_RATE_LIMIT` intentionally; do not remove limits to hide a loop |
| Smoke test fails on selector or per-case fields | Render still serves an older commit without the final `/agentic` selector | Commit/push final workspace and trigger a new Render deploy |
| Smoke test finds host paths | Regression in public evidence sanitization | Do not publish the URL; fix `firebreak/evidence.py`, add a test, rebuild, and re-smoke |

## 8. Rollback

- **Fast rollback:** in Render, open the service → **Deploys** → select the last known-good deploy → **Rollback**.
- **Config rollback:** if a bad `FIREBREAK_JUDGE_ALLOWED_HOSTS` value locked out pages, clear that env var (or restore the previous hostname) and redeploy.
- **Image rollback:** redeploy the previous Git commit from `main` only if it still includes the required evidence paths; the service is stateless so no database rollback is needed.
- **If compromised or misconfigured:** suspend the Render service or remove its public URL from the Devpost submission; never switch Render to the privileged local console.

## 9. What Render does not prove

- No human approval, upstream merge, or production patch promotion.
- No live model inference: pages and APIs recompute from preserved artifacts.
- No external security audit, SLA, or multi-tenant isolation.
- Free-plan spin-down means the first judge request after idle can be slow.
