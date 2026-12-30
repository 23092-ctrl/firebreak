# Mission 14 — Deployment Report

**Date:** 2026-12-27  
**Image Built:** `firebreak-judge:m14` (also tagged `firebreak-judge:test`)  
**Image ID:** `sha256:6f002acb32701dfc2f25a60fad5a8efa0f8472a9cea8c2b9b726ef0c1bbb3729`  
**Image Size:** `205,638,538` bytes (~196 MiB)  
**Public Hosting Status:** **BLOCKED — no hosting credentials, domain, or deployment authorization supplied.** No external server, tunnel, paid resource, or fabricated public URL was created.

---

## 1. Local Container Verification (Read-Only, Non-Root)

Command executed:
```bash
docker build -t firebreak-judge:test -t firebreak-judge:m14 .
docker run -d --name firebreak-judge-m14-smoke \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 127.0.0.1:17860:7860 firebreak-judge:m14
```

Observed results:
- `docker inspect`: `Health=healthy`, `User=65534:65534`, `ReadOnly=true`.
- `docker exec ... id`: `uid=65534(nobody) gid=65534(nogroup) groups=65534(nogroup)`.
- All 15 page, health, and JSON API routes returned `200 OK`:
  `/`, `/judge`, `/workflow`, `/ai-repair`, `/compare`, `/repo-guard`, `/healthz`,
  `/api/judge`, `/api/workflow`, `/api/evidence-closure`, `/api/ai-repair`,
  `/api/ai-targets`, `/api/compare`, `/api/repo-guard`, `/api/repo-guard-llm`.
- All 8 JSON API routes carried `Cache-Control: no-store`, `X-Permitted-Cross-Domain-Policies: none`, valid JSON, and zero host-local paths (`/home/`, `/Users/`).
- HTML pages carried `Cache-Control: public, max-age=300` and `Content-Security-Policy` starting with `default-src 'self'`.
- All 7 `/api/verify?claim=...` claims matched expected outcomes:
  - `run8_outcomes` → `VERIFIED` (2 receipts)
  - `run8_chain` → `VERIFIED` (3 receipts)
  - `bigpickle_repair` → `VERIFIED` (3 receipts)
  - `bigpickle_autonomous` → `CONTRADICTED` (2 receipts)
  - `bigpickle_full_suite` → `CONTRADICTED` (1 receipt)
  - `additional_targets` → `VERIFIED` (6 receipts)
  - `mission14_full_suite_closure` → `VERIFIED` (5 receipts)
- Malformed/unknown claims (`../../etc/passwd`, `NOPE`) returned `400`.
- Mutating methods (`POST /api/verify`, `DELETE /api/workflow`, `PUT /`) returned `405` with `Allow: GET, HEAD`.
- Temporary smoke container removed cleanly after verification.

---

## 2. Deployment Configuration (When Hosting Is Authorized)

The image is ready for any container host (Fly.io, Render, Cloud Run, Railway, Hugging Face Spaces Docker, or a TLS reverse proxy):

- Listen port: `PORT` env var (defaults to `7860`), bind host `FIREBREAK_JUDGE_HOST=0.0.0.0`.
- Recommended env vars for public hosting:
  - `FIREBREAK_JUDGE_ALLOWED_HOSTS=<public-domain>,127.0.0.1`
  - `FIREBREAK_JUDGE_RATE_LIMIT=120` (plus edge/CDN rate limiting behind TLS)
- Runtime flags: `--read-only`, `--cap-drop ALL`, `--security-opt no-new-privileges:true`, `--tmpfs /tmp:rw,noexec,nosuid,size=16m`.
- Health check endpoint: `GET /healthz` → `{"ok": true, "mode": "read-only"}`.
- Outbound network: **not required** at runtime.
- Never deploy `firebreak.server` (the privileged local console) in place of `firebreak.judge`.

---

## 3. Sandbox Image Note

A separate image `firebreak-sandbox:pypa-full` (`sha256:58a2e306216caa6d77f27f108aa70dcdfe070252b127af1cacabffecd316b4fe`) exists locally strictly for Mission 14 offline `pypa/packaging` full-suite closure. It is **not** embedded in or mounted to `firebreak-judge:m14`.
