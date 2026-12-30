"""Firebreak console API. One demo production environment with continuous customer traffic.

  POST /api/chaos/{fault}     inject a fault (bad_deploy | schema_drift | slow_dependency | malformed_dependency)
  POST /api/reset             restore the healthy baseline
  POST /api/autopilot         {"on": bool} - watcher opens an incident by itself on SLO breach
  POST /api/respond           start an incident run now
  POST /api/incidents/{id}/approve | reject   operator decision on a pending code patch
  GET  /api/state, /api/timeseries, /api/incidents, /api/incidents/{id}, /api/benchmark

Run: .venv/bin/python -m firebreak.server   (http://127.0.0.1:8080)
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import os
import random
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from urllib.parse import urlsplit

from . import actions as A, bench, evidence, policy, telemetry
from .agents import RuleAgent
from .engine import Engine
from .runtime import ROOT, Environment, Spec, sweep
from .store import Store, verify_chain
from .traffic import Background

PROD_PORT = int(os.environ.get("FIREBREAK_PROD_PORT", "18800"))
AGENT = os.environ.get("FIREBREAK_AGENT", "council")      # "council", "routed", "llm" (single model) or "rules"
WEB = ROOT / "web"


class Console:
    def __init__(self):
        self.env = Environment("demo-prod", PROD_PORT)
        (ROOT / "runtime").mkdir(exist_ok=True)
        self.store = Store(str(ROOT / "runtime" / "incidents.db"))
        self.lock = threading.Lock()
        self.respond_lock = threading.Lock()
        self.inject_lock = threading.RLock()
        self.injecting = False
        self.bg: Background | None = None
        self.active: str | None = None
        self.worker: threading.Thread | None = None
        self.autopilot = True
        self.pending: dict | None = None            # {incident, action, specs_hash, event, decision}
        self.agent_name = AGENT
        self.last_fault: str | None = None

    # ------------------------------------------------------------ environment
    def reset(self):
        with self.lock:
            with self.inject_lock:
                self.injecting = True
                try:
                    if self.bg:
                        self.bg.stop()
                    self.env.destroy(); sweep()
                    self.env.up({"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}, reason="console reset")
                    self.bg = Background(PROD_PORT, seed=random.randint(1, 10**6)).start()
                    self.active = self.pending = self.worker = None
                    self.last_fault = None
                finally:
                    self.injecting = False

    def chaos(self, fault: str):
        if fault not in bench.TRUTH:
            raise HTTPException(400, f"unknown fault {fault}")
        with self.inject_lock:
            if self.worker and self.worker.is_alive():
                raise HTTPException(409, "an incident is already being handled")
            self.injecting = True
            try:
                bench.inject(self.env, fault, random.Random())
                self.last_fault = fault
            finally:
                self.injecting = False

    # ------------------------------------------------------------ incidents
    def make_agent(self):
        if self.agent_name == "rules":
            return RuleAgent()
        if self.agent_name == "council":
            from .council import CouncilAgent
            return CouncilAgent()
        if self.agent_name == "routed":
            from .router import RoutedAgent
            return RoutedAgent()
        from .open_agent import OpenModelAgent
        return OpenModelAgent()

    def approver(self, act, cand, verdict):
        ev = threading.Event()
        self.pending = dict(incident=self.active, action=act.model_dump(), action_hash=A.action_hash(act),
                            specs_hash=policy.specs_hash(cand), shadow_passed=verdict.get("passed"), event=ev, decision=None)
        ev.wait(timeout=600)
        p, self.pending = self.pending, None
        if p and p["decision"] == "approve":
            return dict(operator="console-operator", action_hash=p["action_hash"], specs_hash=p["specs_hash"])
        return None

    def respond(self):
        with self.inject_lock:
            if self.injecting:
                raise HTTPException(409, "fault injection in progress")
            with self.respond_lock:
                if self.worker and self.worker.is_alive():
                    raise HTTPException(409, "an incident is already being handled")

                def work():
                    Engine(self.env, self.store, self.make_agent(), approver=self.approver, log=lambda *a: None,
                           on_incident=lambda inc: setattr(self, "active", inc)).run(scenario=self.last_fault or "")
                self.worker = threading.Thread(target=work, daemon=True); self.worker.start()

    def watch(self):
        while True:
            time.sleep(2.0)
            try:
                with self.inject_lock:
                    if self.autopilot and not self.injecting and not (self.worker and self.worker.is_alive()):
                        if telemetry.slo_status(self.env, window_s=10)["state"] == "BREACH":
                            self.respond()
            except Exception:
                pass

    # ------------------------------------------------------------ views
    def timeseries(self, seconds=120):
        now = time.time(); reqs = [r for r in self.env.read_jsonl("requests") if r["ts"] >= now - seconds]
        buckets = {}
        for r in reqs:
            b = int(r["ts"] // 2 * 2); d = buckets.setdefault(b, dict(t=b, n=0, err=0, ms=[]))
            d["n"] += 1; d["err"] += r["status"] >= 500; d["ms"].append(r["ms"])
        out = []
        for b in sorted(buckets):
            d = buckets[b]; ms = sorted(d.pop("ms")); d["p95"] = ms[int(0.95 * (len(ms) - 1))] if ms else 0; out.append(d)
        return out


C = Console()


@asynccontextmanager
async def lifespan(app: FastAPI):
    C.reset(); threading.Thread(target=C.watch, daemon=True).start()
    yield


app = FastAPI(title="Firebreak console", lifespan=lifespan)

ALLOWED_HOSTS = {h.strip().lower() for h in os.environ.get(
    "FIREBREAK_ALLOWED_HOSTS", "127.0.0.1,localhost,::1,testserver").split(",") if h.strip()}
CONSOLE_TOKEN_ENV = "FIREBREAK_CONSOLE_TOKEN"
ALLOW_NONLOOPBACK_ENV = "FIREBREAK_ALLOW_NONLOOPBACK"
RATE_LIMIT_REQUESTS = int(os.environ.get("FIREBREAK_RATE_LIMIT_REQUESTS", "120"))
RATE_LIMIT_WINDOW_S = float(os.environ.get("FIREBREAK_RATE_LIMIT_WINDOW_S", "10"))
MAX_API_BODY_BYTES = int(os.environ.get("FIREBREAK_MAX_API_BODY_BYTES", "65536"))
_rate_lock = threading.Lock()
_rate_hits: dict[str, list[float]] = {}


def _console_token() -> str | None:
    raw = os.environ.get(CONSOLE_TOKEN_ENV, "")
    if not raw:
        return None
    if len(raw) < 16 or len(raw) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise ValueError("invalid console token configuration")
    return raw


def _bearer_token(request) -> str | None:
    header = request.headers.get("authorization") or ""
    if not header.startswith("Bearer "):
        return None
    return header[7:]


def _rate_limited(request) -> float | None:
    if RATE_LIMIT_REQUESTS <= 0 or RATE_LIMIT_WINDOW_S <= 0:
        return None
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _rate_lock:
        hits = [t for t in _rate_hits.get(key, []) if now - t < RATE_LIMIT_WINDOW_S]
        if len(hits) >= RATE_LIMIT_REQUESTS:
            _rate_hits[key] = hits
            return max(0.0, RATE_LIMIT_WINDOW_S - (now - hits[0]))
        hits.append(now)
        _rate_hits[key] = hits
        if len(_rate_hits) > 4096:
            for k in [k for k, v in _rate_hits.items() if not v or now - v[-1] >= RATE_LIMIT_WINDOW_S]:
                del _rate_hits[k]
    return None


def reset_rate_limiter() -> None:
    with _rate_lock:
        _rate_hits.clear()


def validate_bind_security(host: str) -> None:
    raw = (host or "").strip().strip("[]").lower()
    try:
        loopback = ipaddress.ip_address(raw).is_loopback
    except ValueError:
        loopback = raw == "localhost"
    if loopback:
        return
    try:
        token = _console_token()
    except ValueError:
        raise RuntimeError(f"invalid {CONSOLE_TOKEN_ENV} configuration")
    if token is None:
        raise RuntimeError(f"refusing non-loopback bind without {CONSOLE_TOKEN_ENV}")
    if os.environ.get(ALLOW_NONLOOPBACK_ENV) != "1":
        raise RuntimeError(f"refusing non-loopback bind; set {ALLOW_NONLOOPBACK_ENV}=1 only after an independent security review")


def _host_name(host_header: str) -> str:
    host = (host_header or "").strip().lower()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return host.rsplit(":", 1)[0] if ":" in host else host


@app.middleware("http")
async def local_request_guard(request, call_next):
    host = (request.headers.get("host") or "").strip().lower()
    if _host_name(host) not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "disallowed Host header"}, status_code=403)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin is not None:
            parts = urlsplit(origin)
            if parts.scheme not in ("http", "https") or parts.netloc.lower() != host:
                return JSONResponse({"detail": "cross-origin request rejected"}, status_code=403)
        if (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":
            return JSONResponse({"detail": "cross-site request rejected"}, status_code=403)
    path = request.url.path
    if path.startswith("/api/"):
        if MAX_API_BODY_BYTES >= 0:
            try:
                length = int(request.headers.get("content-length") or "0")
            except ValueError:
                return JSONResponse({"detail": "invalid Content-Length"}, status_code=400)
            if length > MAX_API_BODY_BYTES:
                return JSONResponse({"detail": "request body too large"}, status_code=413)
        retry = _rate_limited(request)
        if retry is not None:
            return JSONResponse({"detail": "rate limit exceeded"}, status_code=429,
                                headers={"Retry-After": str(max(1, int(retry + 0.999)))})
        try:
            expected = _console_token()
        except ValueError:
            return JSONResponse({"detail": "console token configuration invalid"}, status_code=503)
        if expected is not None:
            supplied = _bearer_token(request)
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied, expected):
                return JSONResponse({"detail": "missing or invalid console token"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
    return await call_next(request)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/state")
def state():
    specs = {k: v.to_dict() for k, v in C.env.specs().items()}
    p = C.pending
    return dict(specs=specs, fault=C.env.fault(), last_fault=C.last_fault, slo=telemetry.slo_status(C.env, window_s=10),
                autopilot=C.autopilot, agent=C.agent_name, active=C.active, active_state=C.store.state(C.active) if C.active else None,
                busy=bool(C.worker and C.worker.is_alive()), policy=dict(version=policy.POLICY["version"], hash=policy.policy_hash()),
                pending=None if not p else {k: v for k, v in p.items() if k != "event"})


@app.get("/api/timeseries")
def timeseries():
    return C.timeseries()


@app.post("/api/reset")
def reset():
    with C.inject_lock:
        if C.worker and C.worker.is_alive():
            raise HTTPException(409, "incident in progress")
        C.reset()
    return {"ok": True}


@app.post("/api/chaos/{fault}")
def chaos(fault: str):
    C.chaos(fault); return {"ok": True, "fault": fault}


@app.post("/api/autopilot")
def autopilot(body: dict):
    C.autopilot = bool(body.get("on")); return {"autopilot": C.autopilot}


@app.post("/api/agent")
def agent(body: dict):
    if body.get("agent") not in ("council", "llm", "rules"):
        raise HTTPException(400, "agent must be council, llm or rules")
    C.agent_name = body["agent"]; return {"agent": C.agent_name}


@app.post("/api/respond")
def respond():
    C.respond(); return {"ok": True}


@app.post("/api/incidents/{inc}/{decision}")
def decide(inc: str, decision: str):
    with C.lock:
        p = C.pending
        if not p or p["incident"] != inc or decision not in ("approve", "reject"):
            raise HTTPException(404, "no pending approval for this incident")
        if p.get("decision") is not None:
            raise HTTPException(409, "approval already decided for this incident")
        p["decision"] = decision
        p["event"].set()
    return {"ok": True, "decision": decision}


@app.get("/api/incidents")
def incidents():
    return C.store.incidents()


@app.get("/api/incidents/{inc}")
def incident(inc: str):
    evs = C.store.events(inc)
    if not evs:
        raise HTTPException(404, "unknown incident")
    return dict(id=inc, state=C.store.state(inc), events=[e["event"] for e in evs], head=evs[-1]["hash"],
                verify=verify_chain(evs, inc))


@app.get("/api/benchmark")
def benchmark():
    files = [ROOT / "results" / "bench.jsonl"] + sorted((ROOT / "results").glob("run*/bench.jsonl"), reverse=True)
    p = next((f for f in files if f.exists()), None)
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p else []


@app.get("/compare")
def compare_page():
    return FileResponse(WEB / "compare.html")


@app.get("/api/compare")
def compare_artifact():
    p = ROOT / "results" / "compare" / "latest.json"
    if not p.exists():
        raise HTTPException(404, "no comparison artifact yet; run: .venv/bin/python -m firebreak.compare --candidate both")
    return json.loads(p.read_text())


@app.get("/repo-guard")
def repo_guard_page():
    return FileResponse(WEB / "repo.html")


@app.get("/ai-repair")
def ai_repair_page():
    return FileResponse(WEB / "ai-repair.html")


@app.get("/api/ai-repair")
def ai_repair_artifact():
    try:
        return evidence.ai_repair_summary()
    except evidence.ArtifactMissing as exc:
        raise HTTPException(404, str(exc))


@app.get("/api/repo-guard")
def repo_guard_artifact():
    p = ROOT / "results" / "repo_guard" / "latest.json"
    if not p.exists():
        raise HTTPException(404, "no repository guard artifact yet; run: .venv/bin/python -m firebreak.repo_guard --demo")
    return json.loads(p.read_text())


@app.get("/api/repo-guard-llm")
def repo_guard_llm_artifact():
    p = ROOT / "results" / "repo_guard_llm" / "latest.json"
    if not p.exists():
        raise HTTPException(404, "no model-generated repository artifact yet; run: .venv/bin/python -m firebreak.repo_llm --attempts 5")
    return json.loads(p.read_text())


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")


if __name__ == "__main__":
    import uvicorn
    host = os.environ.get("FIREBREAK_HOST", "127.0.0.1")
    try:
        validate_bind_security(host)
    except RuntimeError as e:
        raise SystemExit(str(e))
    uvicorn.run(app, host=host, port=int(os.environ.get("FIREBREAK_PORT", "8080")))
