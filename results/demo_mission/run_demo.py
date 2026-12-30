"""Drive the real Firebreak console through the final mission demonstration.

The server must already be running (default http://127.0.0.1:8080). This driver
only uses the public HTTP API and records the observed timeline; it does not
modify source code or synthesize events.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = os.environ.get("FIREBREAK_DEMO_URL", "http://127.0.0.1:8080").rstrip("/")
OUT = Path(__file__).resolve().parent


def call(method: str, path: str, body: dict | None = None, timeout: float = 30):
    data = None if body is None else json.dumps(body).encode()
    req = Request(BASE + path, data=data, method=method,
                  headers={"Content-Type": "application/json"} if data is not None else {})
    try:
        with urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except HTTPError as e:
        raise RuntimeError(f"{method} {path} -> {e.code}: {e.read().decode()}") from e


def get(path: str):
    return call("GET", path)


def post(path: str, body: dict | None = None):
    return call("POST", path, body if body is not None else {})


def utc():
    return datetime.now(timezone.utc).isoformat()


def wait(predicate, label: str, timeout: float = 180.0, interval: float = 1.0):
    start = time.time()
    last = None
    while time.time() - start < timeout:
        last = predicate()
        if last:
            return last
        time.sleep(interval)
    raise AssertionError(f"timed out waiting for {label}; last={str(last)[:500]}")


def healthy(label: str):
    wait(lambda: (lambda s: s if s["slo"]["state"] == "OK" and not s["busy"]
                  and s["active"] is None and s["pending"] is None else None)(get("/api/state")),
         f"healthy baseline: {label}", timeout=90)


def reset(label: str):
    wait(lambda: get("/api/state")["busy"] is False, f"worker idle before reset: {label}", timeout=30)
    for _ in range(20):
        try:
            post("/api/reset")
            break
        except RuntimeError as e:
            if "409" not in str(e):
                raise
            time.sleep(0.5)
    else:
        raise AssertionError("reset remained busy")
    healthy(label)
    return {"at": utc(), "state": get("/api/state")}


def terminal_state(inc: str):
    detail = get(f"/api/incidents/{inc}")
    return detail if detail["state"] in ("RESOLVED", "ESCALATED", "FAILED") else None


def kinds(events, kind):
    return [e for e in events if e.get("type") == kind]


def incident_record(inc: str):
    detail = get(f"/api/incidents/{inc}")
    evs = detail["events"]
    return {
        "id": inc,
        "state": detail["state"],
        "head": detail["head"],
        "verify": detail["verify"],
        "event_count": len(evs),
        "events": evs,
        "summary": {
            "diagnosis_rounds": [
                {
                    "requested_agent": e.get("requested_agent"),
                    "agent": e.get("agent"),
                    "outcome": e.get("outcome"),
                    "evidence_checks": e.get("evidence_check", []),
                    "hypotheses": e.get("hypotheses", []),
                    "fallback": e.get("fallback"),
                }
                for e in kinds(evs, "diagnosis")
            ],
            "proposals": [
                {k: e.get(k) for k in ("action", "action_hash", "agent", "attempt", "rationale", "resolved_edits")}
                for e in kinds(evs, "proposal")
            ],
            "shadow_verdicts": [
                {k: e.get(k) for k in ("attempt", "passed", "checks", "stats", "sandbox", "specs_hash")}
                for e in kinds(evs, "shadow_verdict")
            ],
            "gates": [
                {k: e.get(k) for k in ("attempt", "decision", "checks", "policy_version", "policy_hash")}
                for e in kinds(evs, "gate")
            ],
            "approvals": kinds(evs, "approval"),
            "promoting_transitions": [e for e in evs if e.get("frm") == "PROMOTING"],
            "recoveries": [
                {k: e.get(k) for k in ("recovered", "n", "statuses", "error_rate", "p95_ms", "error")}
                for e in kinds(evs, "recovery")
            ],
            "terminal": [e for e in evs if e.get("to") in ("RESOLVED", "ESCALATED", "FAILED")],
            "errors": [e for e in evs if e.get("type") in ("escalated", "error", "failure")],
        },
    }


def run_rules_schema_drift():
    post("/api/agent", {"agent": "rules"})
    baseline = reset("before rules schema_drift")
    post("/api/chaos/schema_drift")
    inc = wait(lambda: get("/api/state")["pending"] or get("/api/state")["active"],
               "rules schema_drift incident")
    inc_id = inc["incident"] if isinstance(inc, dict) and "incident" in inc else inc
    detail = wait(lambda: terminal_state(inc_id), f"rules schema_drift terminal for {inc_id}", timeout=180)
    rec = incident_record(inc_id)
    assert detail["state"] == "ESCALATED", detail["state"]
    assert rec["verify"]["ok"] is True
    gates = rec["summary"]["gates"]
    assert gates and gates[0]["decision"] == "REJECT"
    assert any(c["id"] == "P1_ownership" and c["status"] == "FAIL" for c in gates[0]["checks"])
    assert not rec["summary"]["promoting_transitions"]
    final_state = get("/api/state")
    assert final_state["specs"]["inventory"]["release"] == "v2"
    assert final_state["specs"]["checkout"]["release"] == "v1"
    return {"baseline": baseline, "final_state": final_state, "incident": rec}


def run_llm_schema_drift():
    post("/api/agent", {"agent": "llm"})
    baseline = reset("before llm schema_drift")
    post("/api/chaos/schema_drift")
    inc_id = wait(lambda: get("/api/state")["active"], "llm schema_drift incident")
    approval = None
    approved = False
    deadline = time.time() + 600
    while time.time() < deadline:
        detail = get(f"/api/incidents/{inc_id}")
        if detail["state"] in ("RESOLVED", "ESCALATED", "FAILED"):
            break
        state = get("/api/state")
        pending = state.get("pending")
        if (not approved and pending and pending.get("incident") == inc_id
                and state.get("active_state") == "AWAITING_APPROVAL"
                and pending.get("shadow_passed") is True):
            approval = pending
            approved = True
            post(f"/api/incidents/{inc_id}/approve")
        time.sleep(1)
    else:
        raise AssertionError("llm schema_drift timed out")
    rec = incident_record(inc_id)
    assert rec["state"] == "RESOLVED", (rec["state"], rec["summary"]["terminal"])
    assert rec["verify"]["ok"] is True
    assert approval is not None, "no pending approval observed"
    assert any(a.get("granted") is True for a in rec["summary"]["approvals"])
    assert rec["summary"]["promoting_transitions"]
    assert any(r.get("recovered") is True for r in rec["summary"]["recoveries"])
    assert any(p["kind"] == "code_patch" for p in (x["action"] for x in rec["summary"]["proposals"]))
    # Evidence checking must be observable and must reject at least one unsupported hypothesis.
    assert any(round_["evidence_checks"] for round_ in rec["summary"]["diagnosis_rounds"])
    assert any(any(c.get("rejected") for c in round_["evidence_checks"])
               for round_ in rec["summary"]["diagnosis_rounds"])
    # Shadow must pass all invariants, including compatibility, for the accepted patch.
    assert rec["summary"]["shadow_verdicts"] and all(
        v["passed"] for v in rec["summary"]["shadow_verdicts"]
    )
    assert any(any(c["id"] == "V6_backward_compatible" and c["status"] == "PASS"
                   for c in v["checks"]) for v in rec["summary"]["shadow_verdicts"])
    final_state = get("/api/state")
    assert final_state["specs"]["checkout"]["release"].startswith("v1-p")
    assert final_state["specs"]["inventory"]["release"] == "v2"
    return {
        "baseline": baseline,
        "pending_approval_observed": approval,
        "final_state": final_state,
        "incident": rec,
    }


def main():
    started = utc()
    state = get("/api/state")
    rows = get("/api/benchmark")
    summary = {
        "started_at": started,
        "base_url": BASE,
        "server_initial_state": state,
        "benchmark_rows_exposed": len(rows),
        "scenes": {},
    }
    try:
        summary["scenes"]["rules_schema_drift"] = run_rules_schema_drift()
        summary["scenes"]["llm_schema_drift"] = run_llm_schema_drift()
        summary["final_reset"] = reset("after demo")
        summary["ok"] = True
    except Exception as e:
        summary["ok"] = False
        summary["error"] = f"{type(e).__name__}: {e}"
        summary["server_state_at_error"] = get("/api/state")
        raise
    finally:
        summary["finished_at"] = utc()
        (OUT / "demo_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({
        "ok": summary["ok"],
        "rules_state": summary["scenes"]["rules_schema_drift"]["incident"]["state"],
        "llm_state": summary["scenes"]["llm_schema_drift"]["incident"]["state"],
        "llm_approval": summary["scenes"]["llm_schema_drift"]["pending_approval_observed"],
        "benchmark_rows": summary["benchmark_rows_exposed"],
    }, indent=2))


if __name__ == "__main__":
    main()
