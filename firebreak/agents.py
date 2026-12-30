"""Agent interfaces, the shared read-only tool surface, and the deterministic baseline agent.

Agents only READ through tools and only PROPOSE typed actions. They never deploy; the engine does that after
shadow proof + policy gate. The rule agent is both the no-LLM fallback and the benchmark baseline.
"""
from __future__ import annotations

import difflib
import json
import subprocess
import time
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from . import telemetry
from .runtime import Environment, release_dir

Category = Literal["bad_deploy", "dependency_contract_change", "dependency_latency", "unknown"]


class Hypothesis(BaseModel):
    category: Category
    service: str
    summary: str = Field(max_length=400)
    evidence: list[str] = Field(default_factory=list, max_length=8)


class Diagnosis(BaseModel):
    outcome: Literal["ROOT_CAUSE_IDENTIFIED", "AMBIGUOUS", "INSUFFICIENT_EVIDENCE"]
    hypotheses: list[Hypothesis] = Field(default_factory=list, max_length=4)


class Proposal(BaseModel):
    action: dict                      # validated by actions.parse
    rationale: str = Field(max_length=600)


class ReviewFinding(BaseModel):
    severity: Literal["low", "medium", "high"]
    code: Literal["compatibility", "ownership", "repeat", "unsafe_code", "evidence_gap", "scope"]
    detail: str = Field(max_length=240)


class ReviewVerdict(BaseModel):
    decision: Literal["ACCEPT", "REVISE"]
    summary: str = Field(max_length=280)
    findings: list[ReviewFinding] = Field(default_factory=list, max_length=3)


@dataclass
class Context:
    """Everything an agent may know about an incident; produced deterministically."""
    env: Environment
    since: float
    attempts: list[dict] = field(default_factory=list)   # [{action, shadow: verdict summary, gate: decision}]
    digest: dict | None = None


# ---------------------------------------------------------------- read-only tools (shared by all agents)
def tool_slo(ctx: Context) -> dict:
    return telemetry.slo_status(ctx.env)


def tool_error_clusters(ctx: Context) -> list[dict]:
    return telemetry.error_clusters(ctx.env, ctx.since)


def tool_deploy_history(ctx: Context) -> list[dict]:
    return telemetry.deploy_history(ctx.env)


def tool_running(ctx: Context) -> dict:
    return {k: v.to_dict() for k, v in ctx.env.specs().items()}


def tool_release_diff(ctx: Context, service: str, from_release: str, to_release: str) -> str:
    a = (release_dir(service, from_release) / "app.py").read_text().splitlines()
    b = (release_dir(service, to_release) / "app.py").read_text().splitlines()
    return "\n".join(difflib.unified_diff(a, b, f"{service}/{from_release}", f"{service}/{to_release}", n=2, lineterm=""))[:4000]


def tool_source(ctx: Context, service: str, release: str, line: int, radius: int = 12) -> str:
    src = (release_dir(service, release) / "app.py").read_text().splitlines()
    lo, hi = max(0, line - radius - 1), min(len(src), line + radius)
    return "\n".join(f"{i + 1:4d}  {src[i]}" for i in range(lo, hi))


def tool_probe_dependency(ctx: Context, sku: str = "sku1") -> dict:
    """Read-only GET to inventory from inside the checkout container (what checkout actually receives)."""
    code = ("import json,sys,time,urllib.parse,urllib.request;t=time.time();"
            "u='http://inventory:8000/stock/'+urllib.parse.quote(sys.argv[1],safe='');"
            "b=urllib.request.urlopen(u,timeout=3).read().decode();"
            "print(json.dumps({'latency_ms':round((time.time()-t)*1000,1),'body':b}))")
    t0 = time.time()
    try:
        p = subprocess.run(["docker", "exec", ctx.env.container("checkout"), "python", "-c", code, str(sku)],
                           capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return dict(ok=False, error="probe timed out", elapsed_ms=round((time.time() - t0) * 1000))
    except OSError as e:
        return dict(ok=False, error=str(e)[:200], elapsed_ms=round((time.time() - t0) * 1000))
    if p.returncode != 0:
        return dict(ok=False, error=p.stderr.strip().splitlines()[-1][:200] if p.stderr.strip() else "probe failed",
                    elapsed_ms=round((time.time() - t0) * 1000))
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1])
        return dict(ok=True, latency_ms=float(out["latency_ms"]), body=str(out.get("body", ""))[:500])
    except (ValueError, IndexError, KeyError, TypeError):
        return dict(ok=False, error="malformed probe output", elapsed_ms=round((time.time() - t0) * 1000))


TOOLS = {"get_slo_status": tool_slo, "get_error_clusters": tool_error_clusters, "get_deploy_history": tool_deploy_history,
         "get_running_releases": tool_running, "get_release_diff": tool_release_diff, "get_source": tool_source,
         "probe_dependency": tool_probe_dependency}


# ---------------------------------------------------------------- deterministic baseline agent
class RuleAgent:
    name = "rules"

    def diagnose(self, ctx: Context, feedback: str | None = None) -> Diagnosis:
        clusters = tool_error_clusters(ctx); hist = tool_deploy_history(ctx)
        total = sum(c["count"] for c in clusters)
        if not total:
            return Diagnosis(outcome="INSUFFICIENT_EVIDENCE")
        recent = [h for h in hist if h["action"] == "deploy" and h["ts"] >= ctx.since - 120]
        hyps, seen = [], set()
        for c in clusters:
            if c["count"] / total < 0.2:            # ignore minor clusters (e.g. transient errors during a restart)
                continue
            own = [h for h in recent if h["service"] == "checkout" and h["release"] == c["release"]]
            dep = [h for h in recent if h["service"] != "checkout"]
            if c["error"] == "InventoryTimeout" and not dep:
                h = Hypothesis(category="dependency_latency", service="inventory", summary="checkout times out calling inventory",
                               evidence=[f"{c['count']}/{total} errors: InventoryTimeout"])
            elif own:
                h = Hypothesis(category="bad_deploy", service="checkout", summary=f"errors began with checkout release {c['release']}",
                               evidence=[f"{c['count']}/{total} errors: {c['error']} in release {c['release']}"])
            elif dep:
                h = Hypothesis(category="dependency_contract_change", service=dep[-1]["service"],
                               summary=f"errors began after {dep[-1]['service']} release {dep[-1]['release']}",
                               evidence=[f"{c['count']}/{total} errors: {c['error']} {c['sample']}"])
            else:
                continue
            if (h.category, h.service) not in seen:
                seen.add((h.category, h.service)); hyps.append(h)
        if not hyps:
            return Diagnosis(outcome="INSUFFICIENT_EVIDENCE")
        return Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED" if len(hyps) == 1 else "AMBIGUOUS", hypotheses=hyps)

    def propose(self, ctx: Context, dx: Diagnosis) -> Proposal | None:
        tried = [a["action"] for a in ctx.attempts]
        hist = tool_deploy_history(ctx)
        for h in dx.hypotheses:
            if h.category == "bad_deploy":
                last = [x for x in hist if x["action"] == "deploy" and x["service"] == "checkout"]
                prev = (last[-1].get("previous") or {}).get("release") if last else None
                a = dict(kind="rollback", service="checkout", to_release=prev) if prev else None
            elif h.category == "dependency_latency":
                a = dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "0.2", "FALLBACK": "accept_pending"})
            elif h.category == "dependency_contract_change":
                last = [x for x in hist if x["action"] == "deploy" and x["service"] == h.service]
                prev = (last[-1].get("previous") or {}).get("release") if last else None
                a = dict(kind="rollback", service=h.service, to_release=prev) if prev else None   # gate will refuse: not owned
            else:
                a = None
            if a and a not in tried:
                return Proposal(action=a, rationale=f"rule for {h.category}")
        return None
