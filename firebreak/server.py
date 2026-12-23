"""Firebreak console API. One demo production environment with continuous customer traffic.

  POST /api/chaos/{fault}     inject a fault (bad_deploy | schema_drift | slow_dependency)
  POST /api/reset             restore the healthy baseline
  POST /api/autopilot         {"on": bool} - watcher opens an incident by itself on SLO breach
  POST /api/respond           start an incident run now
  POST /api/incidents/{id}/approve | reject   operator decision on a pending code patch
  GET  /api/state, /api/timeseries, /api/incidents, /api/incidents/{id}, /api/benchmark

Run: .venv/bin/python -m firebreak.server   (http://127.0.0.1:8080)
"""
from __future__ import annotations

import json
import os
import random
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import actions as A, bench, policy, telemetry
from .agents import RuleAgent
from .engine import Engine
from .runtime import ROOT, Environment, Spec, sweep
from .store import Store, verify_chain
from .traffic import Background

PROD_PORT = int(os.environ.get("FIREBREAK_PROD_PORT", "18800"))
AGENT = os.environ.get("FIREBREAK_AGENT", "llm")          # "llm" (free/local model) or "rules"
WEB = ROOT / "web"


class Console:
    def __init__(self):
        self.env = Environment("demo-prod", PROD_PORT)
        (ROOT / "runtime").mkdir(exist_ok=True)
        self.store = Store(str(ROOT / "runtime" / "incidents.db"))
        self.lock = threading.Lock()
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
            if self.bg:
                self.bg.stop()
            self.env.destroy(); sweep()
            self.env.up({"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}, reason="console reset")
            self.bg = Background(PROD_PORT, seed=random.randint(1, 10**6)).start()
            self.last_fault = None

    def chaos(self, fault: str):
        if fault not in bench.TRUTH:
            raise HTTPException(400, f"unknown fault {fault}")
        bench.inject(self.env, fault, random.Random())
        self.last_fault = fault

    # ------------------------------------------------------------ incidents
    def make_agent(self):
        if self.agent_name == "rules":
            return RuleAgent()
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
                if self.autopilot and not (self.worker and self.worker.is_alive()):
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
app = FastAPI(title="Firebreak console")


@app.on_event("startup")
def _startup():
    C.reset(); threading.Thread(target=C.watch, daemon=True).start()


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
    if C.worker and C.worker.is_alive():
        raise HTTPException(409, "incident in progress")
    C.reset(); return {"ok": True}


@app.post("/api/chaos/{fault}")
def chaos(fault: str):
    C.chaos(fault); return {"ok": True, "fault": fault}


@app.post("/api/autopilot")
def autopilot(body: dict):
    C.autopilot = bool(body.get("on")); return {"autopilot": C.autopilot}


@app.post("/api/agent")
def agent(body: dict):
    if body.get("agent") not in ("llm", "rules"):
        raise HTTPException(400, "agent must be llm or rules")
    C.agent_name = body["agent"]; return {"agent": C.agent_name}


@app.post("/api/respond")
def respond():
    C.respond(); return {"ok": True}


@app.post("/api/incidents/{inc}/{decision}")
def decide(inc: str, decision: str):
    p = C.pending
    if not p or p["incident"] != inc or decision not in ("approve", "reject"):
        raise HTTPException(404, "no pending approval for this incident")
    p["decision"] = decision; p["event"].set(); return {"ok": True}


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
    p = ROOT / "results" / "bench.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("FIREBREAK_HOST", "127.0.0.1"), port=int(os.environ.get("FIREBREAK_PORT", "8080")))
