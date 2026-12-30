# Mission 14 — Public Portal Security Review

**Date:** 2026-12-27  
**Target:** `firebreak.judge` (public read-only portal) and its separation from `firebreak.server` (local privileged console).  
**Review Type:** Internal code review + automated tests + containerized runtime smoke. **Not** an independent third-party security audit.

---

## 1. Architecture & Privilege Separation

- `firebreak.judge` imports only standard library, `fastapi`, `uvicorn`, `firebreak.evidence`, and `firebreak.analyze.outcome_metrics`.
- Zero imports of `firebreak.server`, `firebreak.repo_guard`, `firebreak.patch_gate`, `docker`, `subprocess`, model clients, or database writers.
- No Docker socket, credentials, API keys, or writable host mounts are attached to the container.
- Container runs as unprivileged `65534:65534` (`nobody:nogroup`) with `--read-only` root filesystem and `--tmpfs /tmp:rw,noexec,nosuid,size=16m`.

---

## 2. Controls Verified

| Control | Implementation | Status / Evidence |
|---|---|---|
| Read-only HTTP enforcement | Middleware rejects any method outside `GET, HEAD` with `405` + `Allow: GET, HEAD` | Verified by `test_mutations_rejected_as_read_only` & Docker smoke |
| Path traversal containment | `evidence._artifact_path()` resolves and requires containment under `ROOT` | Verified by code review; `/api/verify` uses strict allowlist |
| Claim parameter validation | `^[a-z0-9_]{1,64}$` regex + explicit membership check in `_CLAIMS_BY_ID` | Verified by `test_interactive_verifier_rejects_unknown_and_malformed_claims` |
| Host header validation | Rejects empty/malformed Host headers always; optional strict allowlist via `FIREBREAK_JUDGE_ALLOWED_HOSTS` | Verified by `test_host_allowlist_and_rate_limit` |
| Rate limiting on `/api/` | Bounded sliding-window in-memory limiter (`FIREBREAK_JUDGE_RATE_LIMIT`, default 120 rpm/IP, max 4096 keys; `429` + `Retry-After: 60`) | Verified by `test_host_allowlist_and_rate_limit` |
| Output sanitization | `sanitize_public()` strips directory keys and rewrites `/home`, `/Users`, `/root`, `/tmp`, `/mnt` paths across all API loaders | Verified by `test_public_evidence_has_no_host_paths` across 8 API endpoints |
| XSS prevention (`web/workflow.html`) | All dynamic content rendered strictly with `textContent` / DOM creation (`createElement`); zero `innerHTML` with artifact strings | Verified by code review of `web/workflow.html` |
| Security response headers | `CSP`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `COOP: same-origin`, `CORP: same-origin`, `X-Permitted-Cross-Domain-Policies: none` | Applied even on `400`, `405`, and `429` middleware responses |
| Cache policy | `no-store` for `/api/*`; `public, max-age=300` for HTML pages | Verified by `test_security_headers_and_cache_policy` |
| OpenAPI / docs disabled | `docs_url=None, redoc_url=None, openapi_url=None`, `server_header=False` | Code review (`firebreak/judge.py`) |
| Non-root & read-only container | `USER 65534:65534`, `--read-only`, `HEALTHCHECK` on `/healthz` | Verified in Phase F Docker smoke |
| Approval boundary | No approve/promote endpoint exists on `firebreak.judge`; zero auto-approvals | Verified by `/api/workflow` & `test_workflow_and_evidence_closure_endpoints` |

---

## 3. Residual Risks & Honest Disclosures

1. **CSP `'unsafe-inline'`:** Self-contained HTML pages use inline `<style>` and `<script>` blocks, requiring `'unsafe-inline'` in `script-src` and `style-src`. Acceptable risk for a read-only viewer with no auth session, cookies, or mutating routes; moving scripts/styles to external files with nonces or hashes is a recommended follow-up for strict CSP.
2. **In-process rate limiter:** Tracks `request.client.host`. Behind a reverse proxy/CDN, every request may share the proxy IP unless proxy-aware rate limiting (e.g., Cloudflare, Caddy, nginx, Fly.io) is configured. Configure edge rate limiting and TLS before public exposure.
3. **Default `FIREBREAK_JUDGE_ALLOWED_HOSTS`:** Unset by default so PaaS health checks and ephemeral preview hostnames work out of the box (malformed headers are still rejected). Set `FIREBREAK_JUDGE_ALLOWED_HOSTS=your-domain.example,127.0.0.1` in production deployments.
4. **No external security audit:** This review is internal only; no third-party penetration test or independent red-team engagement has been conducted.
5. **Local console (`firebreak.server`):** Remains strictly loopback-only. Never deploy `firebreak.server` publicly.
6. **Conservative `G3_patch_content` false positive:** The secret-scanning regex blocks `specifier_arbitrary_spaced` attempt 2 on the identifier `token`. Preserved intentionally rather than weakened.
