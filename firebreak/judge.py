"""Read-only public judge portal for Firebreak.

This app has no mutating routes, no Docker access, no model client, and no secrets. It is
safe to run on a read-only filesystem and is intended for a hosted public demonstration,
separate from the privileged local console in firebreak.server.

Run: python -m firebreak.judge   (http://127.0.0.1:7860)
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections import deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import evidence

WEB = evidence.ROOT / "web"
READ_ONLY_METHODS = {"GET", "HEAD"}
_CLAIM_ID_RE = re.compile(r"^[a-z0-9_]{1,64}$")
_HOST_HEADER_RE = re.compile(r"^[A-Za-z0-9.\-:\[\]]{1,253}$")
_RATE_WINDOW_S = 60.0
_RATE_MAX_CLIENTS = 4096
_rate_lock = threading.Lock()
_rate_buckets: dict[str, deque[float]] = {}
CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
)


def _allowed_hosts() -> set[str] | None:
    raw = os.environ.get("FIREBREAK_JUDGE_ALLOWED_HOSTS", "").strip()
    if not raw or raw == "*":
        return None
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _rate_limit_rpm() -> int:
    raw = os.environ.get("FIREBREAK_JUDGE_RATE_LIMIT", "120").strip()
    try:
        return max(0, int(raw))
    except ValueError:
        return 120


def _host_allowed(raw_host: str | None) -> bool:
    if not raw_host or not _HOST_HEADER_RE.match(raw_host):
        return False
    allowed = _allowed_hosts()
    if allowed is None:
        return True
    host_only = raw_host.lower()
    if host_only.startswith("["):
        host_only = host_only.split("]", 1)[0] + "]"
    elif ":" in host_only:
        host_only = host_only.rsplit(":", 1)[0]
    return raw_host.lower() in allowed or host_only in allowed


def _check_rate_limit(client_ip: str) -> bool:
    limit = _rate_limit_rpm()
    if limit <= 0:
        return True
    now = time.monotonic()
    cutoff = now - _RATE_WINDOW_S
    with _rate_lock:
        bucket = _rate_buckets.get(client_ip)
        if bucket is None:
            if len(_rate_buckets) >= _RATE_MAX_CLIENTS:
                oldest = next(iter(_rate_buckets))
                _rate_buckets.pop(oldest, None)
            bucket = deque()
            _rate_buckets[client_ip] = bucket
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
    return True


def _reset_rate_limits() -> None:
    with _rate_lock:
        _rate_buckets.clear()


_live_lock = threading.Lock()
_live_manager = None


def _live_config_enabled() -> bool:
    return os.environ.get("FIREBREAK_LIVE_ENABLED", "").strip().lower() in ("1", "true", "yes", "on")


def _get_live_manager():
    """Import the live runner lazily so the default read-only portal never loads it."""
    global _live_manager
    with _live_lock:
        if _live_manager is None:
            from . import live_run

            _live_manager = live_run.LiveManager(live_run.LiveConfig.from_env())
        return _live_manager


def _reset_live_manager() -> None:
    global _live_manager
    with _live_lock:
        _live_manager = None


def _is_live_post(method: str, path: str) -> bool:
    return method == "POST" and path in ("/api/live/run",) and _live_config_enabled()


def _client_ip(request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first and len(first) <= 64 and re.fullmatch(r"[0-9a-fA-F:.\[\]]+", first):
            return first
    return (request.client.host if request.client else "") or "unknown"


def _same_origin(request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True
    host = request.headers.get("host", "")
    try:
        netloc = origin.split("://", 1)[1].split("/", 1)[0]
    except IndexError:
        return False
    return netloc.lower() == host.lower()


app = FastAPI(
    title="Firebreak judge view",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


def _apply_headers(response, path: str) -> None:
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Cache-Control"] = "no-store" if path.startswith("/api/") else "public, max-age=300"


@app.middleware("http")
async def read_only_and_headers(request, call_next):
    path = request.url.path
    if request.method not in READ_ONLY_METHODS and not _is_live_post(request.method, path):
        resp = JSONResponse(
            {"detail": "This is a read-only evidence portal. The interactive console is local-only."},
            status_code=405,
            headers={"Allow": "GET, HEAD"},
        )
        _apply_headers(resp, path)
        return resp
    if path != "/healthz" and not _host_allowed(request.headers.get("host")):
        resp = JSONResponse({"detail": "Host header not allowed."}, status_code=400)
        _apply_headers(resp, path)
        return resp
    if path.startswith("/api/"):
        client_ip = (request.client.host if request.client else "") or "unknown"
        if not _check_rate_limit(client_ip):
            resp = JSONResponse(
                {"detail": "Rate limit exceeded for read-only API; retry shortly."},
                status_code=429,
                headers={"Retry-After": "60"},
            )
            _apply_headers(resp, path)
            return resp
    response = await call_next(request)
    _apply_headers(response, path)
    return response


def _page(name: str) -> FileResponse:
    path = WEB / name
    if not path.is_file():
        raise HTTPException(404, "page not found")
    return FileResponse(path, media_type="text/html; charset=utf-8")


def _artifact(loader):
    try:
        return loader()
    except evidence.ArtifactMissing as exc:
        raise HTTPException(404, str(exc))


@app.get("/", include_in_schema=False)
@app.get("/judge", include_in_schema=False)
def index():
    return _page("judge.html")


@app.get("/compare", include_in_schema=False)
def compare_page():
    return _page("compare.html")


@app.get("/repo-guard", include_in_schema=False)
def repo_guard_page():
    return _page("repo.html")


@app.get("/ai-repair", include_in_schema=False)
def ai_repair_page():
    return _page("ai-repair.html")


@app.get("/workflow", include_in_schema=False)
def workflow_page():
    return _page("workflow.html")


@app.get("/mission15", include_in_schema=False)
def mission15_page():
    return _page("mission15.html")


@app.get("/agentic", include_in_schema=False)
def agentic_page():
    return _page("agentic.html")


@app.get("/playground", include_in_schema=False)
def playground_page():
    return _page("playground.html")


@app.get("/traces", include_in_schema=False)
def traces_page():
    return _page("traces.html")


@app.get("/live", include_in_schema=False)
def live_page():
    return _page("live.html")


@app.get("/healthz")
def healthz():
    mode = "read-only+live-bounded" if _live_config_enabled() else "read-only"
    return {"ok": True, "mode": mode}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/api/judge")
def judge_api():
    return _artifact(evidence.judge_summary)


@app.get("/api/workflow")
def workflow_api():
    return _artifact(evidence.workflow_summary)


@app.get("/api/traces")
def traces_api():
    return _artifact(evidence.trace_index)


@app.get("/api/trace/{trace_id}")
def trace_api(trace_id: str):
    return _artifact(lambda: evidence.agent_trace(trace_id))


@app.get("/api/mission15")
def mission15_api():
    return _artifact(evidence.mission15_summary)


@app.get("/api/agentic-repair")
def agentic_repair_api():
    return _artifact(evidence.agentic_repair_summary)


@app.get("/api/ai-repair")
def ai_repair_api():
    return _artifact(evidence.ai_repair_summary)


@app.get("/api/ai-targets")
def ai_targets_api():
    return _artifact(evidence.ai_target_trials_summary)


@app.get("/api/evidence-closure")
def evidence_closure_api():
    return _artifact(evidence.evidence_closure_summary)


@app.get("/api/compare")
def compare_api():
    return _artifact(lambda: evidence.public_json("results/compare/latest.json"))


@app.get("/api/repo-guard")
def repo_guard_api():
    return _artifact(lambda: evidence.public_json("results/repo_guard/latest.json"))


@app.get("/api/repo-guard-llm")
def repo_guard_llm_api():
    return _artifact(lambda: evidence.public_json("results/repo_guard_llm/latest.json"))


@app.get("/api/verify")
def verify_api(claim: str):
    if not _CLAIM_ID_RE.match(claim) or claim not in evidence._CLAIMS_BY_ID:
        allowed = ", ".join(item["id"] for item in evidence.CLAIM_CATALOG)
        raise HTTPException(400, f"unknown claim; choose one of: {allowed}")
    return _artifact(lambda: evidence.verify_claim(claim))


@app.get("/api/live")
def live_info_api():
    if not _live_config_enabled():
        payload = {
            "enabled": False, "mode": "read-only",
            "reason": "live runs are disabled on this deployment",
            "last_success": None,
        }
        try:
            from . import live_run

            payload["last_success"] = live_run.read_last_success(
                live_run.LiveConfig.from_env().archive_dir
            )
        except Exception:
            pass
        return evidence.sanitize_public(payload)
    from . import live_run

    try:
        payload = _get_live_manager().info()
    except Exception:
        return {"enabled": False, "mode": "live-bounded", "reason": "live runner unavailable"}
    return evidence.sanitize_public(payload)


@app.post("/api/live/run")
def live_run_api(request: Request):
    from . import live_run

    if not _live_config_enabled():
        raise HTTPException(405, "live runs are disabled on this deployment")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(415, "live run requests must use application/json")
    if not _same_origin(request):
        raise HTTPException(403, "cross-origin live run request rejected")
    try:
        manager = _get_live_manager()
        if not manager.config.enabled:
            raise live_run.LiveError(503, "live runs are disabled: model key or target snapshot missing")
        return JSONResponse(manager.submit(_client_ip(request)), status_code=202)
    except live_run.LiveError as exc:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/api/live/run/{run_id}")
def live_run_status_api(run_id: str):
    from . import live_run

    try:
        return evidence.sanitize_public(_get_live_manager().get(run_id))
    except live_run.LiveError as exc:
        raise HTTPException(exc.status_code, exc.detail)



if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")

GATE_BUNDLE_EVIDENCE = evidence.ROOT / "results" / "gate_bundle_evidence"
if GATE_BUNDLE_EVIDENCE.is_dir():
    app.mount("/gate-bundle", StaticFiles(directory=GATE_BUNDLE_EVIDENCE), name="gate-bundle")


def main() -> None:
    import uvicorn

    host = os.environ.get("FIREBREAK_JUDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT") or os.environ.get("FIREBREAK_JUDGE_PORT", "7860"))
    uvicorn.run(app, host=host, port=port, server_header=False)


if __name__ == "__main__":
    main()
