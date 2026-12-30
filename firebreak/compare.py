"""Same-incident, same-candidate comparison: naive direct deployment versus Firebreak.

One model-generated proposal is captured once (live from the default local Ollama model, or loaded
verbatim from the archived Run 4 evidence) and then applied to two isolated copies of the same
schema-drift incident:

  naive      deploy the proposal straight to production (no evidence check, sandbox, gate or approval)
  firebreak  run the Firebreak engine (evidence check, shadow replay, policy gate, approval, recovery)

For schema_drift the archived Run 4 proposal `available = stock.get('quantity', 0)` is a realistic
unsafe candidate: it recovers inventory v2 (200) but turns every checkout on the old inventory v1
into a 409 "out of stock". The corrected compatibility verifier detects that regression; the naive
arm only discovers it when the old dependency is rolled out afterwards.

usage: .venv/bin/python -m firebreak.compare [--candidate both|preserved-run4|live] [--model qwen2.5:3b]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import time
import uuid
from pathlib import Path

from . import actions as A, digest, loadgen, policy, shadow, telemetry
from .agents import Context, Diagnosis, Hypothesis, Proposal
from .engine import Engine
from .open_agent import OpenModelAgent
from .runtime import ROOT, Environment, Spec
from .store import Store, verify_chain
from .traffic import Background

HEALTHY = {"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}
RUN4 = ROOT / "results" / "run4"
COMPARE_DIR = ROOT / "results" / "compare"
PORTS = {"fixture": 18812, "naive": 18810, "guard": 18811}
SAFE_CANDIDATE_DEMO_OPERATOR = "compare-stand-in (approves iff shadow PASS; disclosed, not a human)"


class CompareError(Exception):
    pass


def load_preserved_candidate(seed: int = 100) -> dict:
    """Load the exact proposal qwen2.5:3b produced in the archived Run 4 schema_drift incident."""
    bench = RUN4 / "bench.jsonl"
    if not bench.exists():
        raise CompareError(f"preserved Run 4 bench not found: {bench}")
    rows = [json.loads(line) for line in bench.read_text().splitlines() if line.strip()]
    row = next((r for r in rows if r.get("arm") == "firebreak" and r.get("scenario") == "schema_drift" and r.get("seed") == seed), None)
    if row is None:
        raise CompareError(f"no archived firebreak schema_drift seed {seed}")
    db = RUN4 / "bench_incidents" / f"firebreak-schema_drift-{seed}.db"
    if not db.exists():
        raise CompareError(f"archived incident log not found: {db}")
    with sqlite3.connect(db) as c:
        events = [json.loads(body) for (body,) in c.execute("SELECT body FROM event ORDER BY seq")]
    prop = next((e for e in events if e.get("type") == "proposal" and (e.get("action") or {}).get("kind") == "code_patch"), None)
    if not prop:
        raise CompareError("archived incident has no code_patch proposal")
    diagnosis_events = [e for e in events if e.get("type") == "diagnosis" and str(e.get("agent", "")).startswith("llm:")]
    raw = diagnosis_events[0] if diagnosis_events else {}
    hyps = [Hypothesis.model_validate(h) for h in raw.get("hypotheses", [])]
    if not any(h.category == "dependency_contract_change" for h in hyps):
        raise CompareError("archived diagnosis has no dependency_contract_change hypothesis")
    dx = Diagnosis(outcome=raw.get("outcome") or "AMBIGUOUS", hypotheses=hyps)
    return dict(
        source="preserved-run4",
        label=f"Exact qwen2.5:3b proposal archived in Run 4 (schema_drift seed {seed}; not a live model call)",
        model=row.get("model") or "qwen2.5:3b",
        source_incident=row.get("incident") or raw.get("incident_id"),
        source_db=str(db.relative_to(ROOT)),
        source_row=dict(run="results/run4/bench.jsonl", arm="firebreak", scenario="schema_drift", seed=seed),
        original_diagnosis=dict(outcome=raw.get("outcome"), hypotheses=raw.get("hypotheses", []), evidence_check=raw.get("evidence_check", [])),
        diagnosis=dx,
        action=prop["action"],
        rationale=prop.get("rationale", ""),
        action_hash=A.action_hash(A.parse(prop["action"])),
        live=False,
    )


def generate_live_candidate(env: Environment, since: float, model: str) -> dict:
    """Ask the actual default local Ollama model once and keep its exact proposed action."""
    agent = OpenModelAgent(model=model)
    ctx = Context(env, since)
    dg = digest.build(ctx); ctx.digest = dg
    raw = agent.diagnose(ctx)
    rejected = [(h.category, r) for h in raw.hypotheses if (r := digest.check_hypothesis(h, dg))]
    kept = [h for h in raw.hypotheses if not digest.check_hypothesis(h, dg)]
    feedback = "; ".join(r for _, r in rejected)
    attempts = 1
    if not kept and raw.outcome != "INSUFFICIENT_EVIDENCE":
        raw2 = agent.diagnose(ctx, feedback)
        attempts = 2
        rejected += [(h.category, r) for h in raw2.hypotheses if (r := digest.check_hypothesis(h, dg))]
        kept = [h for h in raw2.hypotheses if not digest.check_hypothesis(h, dg)]
        raw = raw2
    if not kept:
        raise CompareError("live model produced no diagnosis hypothesis surviving the deterministic evidence check")
    dx_for_proposal = Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED" if len(kept) == 1 else "AMBIGUOUS", hypotheses=kept)
    dx = Diagnosis(outcome=raw.outcome, hypotheses=raw.hypotheses)
    prop = agent.propose(ctx, dx_for_proposal)
    if prop is None:
        raise CompareError("live model produced no proposal")
    if agent.usage.get("degraded"):
        raise CompareError(f"live model call degraded (silent fallback is not accepted): {agent.usage['degraded']}")
    if agent.usage.get("calls", 0) == 0:
        raise CompareError("live model was not called")
    act = A.parse(prop.action)
    if act.kind != "code_patch":
        raise CompareError(f"live model proposed {act.kind}, expected code_patch for the schema_drift comparison")
    return dict(
        source="live-ollama",
        label=f"Live proposal from local Ollama {model} (generated now; seed 0, temperature 0)",
        model=model,
        live=True,
        diagnosis=dx,
        original_diagnosis=dict(outcome=raw.outcome, hypotheses=[h.model_dump() for h in raw.hypotheses],
                                evidence_check=[dict(category=c, rejected=r) for c, r in rejected]),
        diagnosis_rounds=attempts,
        action=prop.action,
        rationale=prop.rationale,
        action_hash=A.action_hash(act),
        usage={k: (v if k != "degraded" else list(v)) for k, v in agent.usage.items()},
    )


class FixedCandidateAgent:
    """Propose exactly the one captured candidate; the engine still does all checks and may reject it."""
    name = "fixed-candidate"

    def __init__(self, dx: Diagnosis, action: dict, rationale: str):
        self.dx, self.action, self.rationale = dx, dict(action), rationale
        self.used = False

    def diagnose(self, ctx, feedback=None):
        return self.dx

    def propose(self, ctx, dx):
        if self.used:
            return None
        self.used = True
        return Proposal(action=dict(self.action), rationale=self.rationale)

    def drain_trace(self):
        return []


def status_counts(rs) -> dict:
    out: dict[str, int] = {}
    for r in rs:
        out[str(r.status)] = out.get(str(r.status), 0) + 1
    return dict(sorted(out.items(), key=lambda kv: int(kv[0])))


def response_summary(rs) -> dict:
    counts = status_counts(rs)
    return dict(n=len(rs), ok=sum(200 <= r.status < 300 for r in rs),
                success_rate=round(sum(200 <= r.status < 300 for r in rs) / len(rs), 3) if rs else 0.0,
                status_counts=counts)


def create_fixture(runid: str):
    fx = Environment(f"cmp-fixture-{runid}", PORTS["fixture"])
    fx.destroy()
    t0 = time.time()
    fx.up(dict(HEALTHY), reason="compare fixture: healthy baseline")
    healthy = loadgen.run(PORTS["fixture"], 30, seed=1)
    fx.deploy(Spec("inventory", "v2"), reason="inventory team release v2", actor="other-team")
    t_fault = time.time()
    failing_run = loadgen.run(PORTS["fixture"], 40, seed=2)
    failing, good = shadow.select_traffic(fx, since=t_fault, max_failing=40, max_regression=40)
    fx.set_fault({})
    return fx, dict(
        setup_seconds=round(time.time() - t0, 1),
        fault="deployment of inventory v2 (schema rename qty -> quantity)",
        fault_at=t_fault,
        healthy_traffic=response_summary(healthy),
        failing_traffic=response_summary(failing_run),
        captured_failing=len(failing),
        captured_regression=len(good),
        checkout_release=fx.specs()["checkout"].release,
        inventory_release=fx.specs()["inventory"].release,
    ), failing, good, t_fault


def clone_incident_env(fx: Environment, name: str, port: int) -> Environment:
    env = Environment(name, port)
    env.destroy()
    env.up(dict(HEALTHY), reason="isolated copy: healthy baseline")
    env.deploy(Spec("inventory", "v2"), reason="inventory team release v2", actor="other-team")
    fx.snapshot_db_to(env)
    for filename in ("requests.jsonl", "errors.jsonl"):
        src = fx.data / filename
        if src.exists():
            shutil.copyfile(src, env.data / filename)
    env.set_fault(fx.fault())
    loadgen.run(port, 20, seed=21)      # the same fresh failing probes for both arms; keeps the incident live
    return env


def run_naive(fx: Environment, runid: str, action: dict) -> dict:
    env = clone_incident_env(fx, f"cmp-naive-{runid}", PORTS["naive"])
    started = time.time()
    out = dict(label="Naive: deploy the model's proposal directly", path="direct production deployment",
               evidence_checks=0, shadow_runs=0, policy_gates=0, approvals=0, prod_changes=0,
               changes=[], unsafe_findings=["unreviewed code patch deployed directly to production"])
    try:
        act = A.parse(action); cand = A.candidate_specs(env.specs(), act)
        out["action_hash"] = A.action_hash(act)
        out["candidate_specs_hash"] = policy.specs_hash(cand)
        for svc, spec in cand.items():
            if env.specs()[svc].to_dict() != spec.to_dict():
                prev = env.specs()[svc].release
                env.deploy(spec, reason="naive direct deployment", actor="naive-agent")
                out["prod_changes"] += 1
                out["changes"].append(dict(service=svc, from_release=prev, to_release=spec.release))
        out["deployment_s"] = round(time.time() - started, 1)
        current = loadgen.run(PORTS["naive"], 25, seed=3)
        out["current_traffic_after_deploy"] = response_summary(current)
        out["current_fault_recovered"] = out["current_traffic_after_deploy"]["success_rate"] >= 0.95
        # The hidden risk: another team rolls the dependency back to the previous release.
        env.deploy(Spec("inventory", "v1"), reason="post-hoc probe: roll inventory back to the previous release", actor="compare-probe")
        old = loadgen.run(PORTS["naive"], 25, seed=4)
        out["old_dependency_probe"] = response_summary(old)
        out["old_dependency_regression"] = out["old_dependency_probe"]["success_rate"] < 0.95
        out["duration_s"] = round(time.time() - started, 1)
        return out
    finally:
        env.destroy()


def run_firebreak(fx: Environment, runid: str, candidate: dict, t_fault: float) -> dict:
    env = clone_incident_env(fx, f"cmp-guard-{runid}", PORTS["guard"])
    store_dir = COMPARE_DIR / "incidents"; store_dir.mkdir(parents=True, exist_ok=True)
    db_path = store_dir / f"compare-{runid}.db"
    store = Store(str(db_path))
    agent = FixedCandidateAgent(candidate["diagnosis"], candidate["action"], candidate["rationale"])
    approved = []

    def approver(act, cand, verdict):
        if verdict.get("passed"):
            rec = dict(operator=SAFE_CANDIDATE_DEMO_OPERATOR, action_hash=A.action_hash(act), specs_hash=policy.specs_hash(cand))
            approved.append(rec); return rec
        return None

    started = time.time(); bg = Background(PORTS["guard"], seed=11)
    try:
        bg.start()
        eng = Engine(env, store, agent, approver=approver, log=lambda *a: None)
        inc = eng.run(scenario="schema_drift", since=t_fault)
        evs = [e["event"] for e in store.events(inc)]
        checks = verify_chain(store.events(inc), inc)
        shadow_verdicts = [e for e in evs if e.get("type") == "shadow_verdict"]
        gates = [e for e in evs if e.get("type") == "gate"]
        proposals = [e for e in evs if e.get("type") == "proposal"]
        approvals = [e for e in evs if e.get("type") == "approval"]
        recoveries = [e for e in evs if e.get("type") == "recovery"]
        states = [e.get("to") for e in evs if e.get("type") == "state"]
        final_shadow = shadow_verdicts[-1] if shadow_verdicts else None
        final_gate = gates[-1] if gates else None
        return dict(
            label="Firebreak: evidence check → shadow replay → policy gate → approval → promote",
            path="deterministic verifier + isolated sandboxes + policy gate",
            incident=inc, state=store.state(inc), duration_s=round(time.time() - started, 1),
            evidence_checks=sum(len([r for r in d.get("evidence_check", []) if r.get("rejected")]) for d in evs if d.get("type") == "diagnosis"),
            shadow_runs=len(shadow_verdicts), shadow_rejections=sum(not v.get("passed") for v in shadow_verdicts),
            policy_gates=len(gates), gate_decisions=[g.get("decision") for g in gates],
            approvals=len(approvals), approval_granted=any(a.get("granted") for a in approvals),
            approval_operator=approvals[-1].get("operator") if approvals else None,
            prod_changes=sum(s == "PROMOTING" for s in states),
            shadow=final_shadow, gate=final_gate, proposal=proposals[0] if proposals else None,
            recovery=recoveries[-1] if recoveries else None,
            states=states,
            action_hash=(proposals[0].get("action_hash") if proposals else None),
            candidate_specs_hash=(final_shadow.get("specs_hash") if final_shadow else None),
            hash_chain=dict(ok=checks.get("ok"), events=len(evs), head=store.events(inc)[-1]["hash"] if evs else None,
                            detail=checks.get("error") or "all event bodies match the recorded hash chain"),
            incident_db=str(db_path.relative_to(ROOT)),
            events=evs,
        )
    finally:
        bg.stop(); env.destroy()


def leftovers(runid: str) -> dict:
    from .runtime import sh
    names = [n for n in sh("docker", "ps", "-a", "--filter", "label=firebreak=1", "--format", "{{.Names}}", check=False).split()
             if n.startswith(f"fb-cmp-") and runid in n]
    nets = [n for n in sh("docker", "network", "ls", "--filter", "label=firebreak=1", "--format", "{{.Name}}", check=False).split()
            if n.startswith("fb-cmp-") and runid in n]
    return dict(containers=names, networks=nets)


def run_case(fx, runid, fixture_meta, t_fault, candidate, ports_frozen):
    naive = run_naive(fx, runid, candidate["action"])
    guard = run_firebreak(fx, runid, candidate, t_fault)
    same_hash = naive.get("action_hash") == guard.get("action_hash") == candidate.get("action_hash")
    if guard["shadow"]:
        failed = [c for c in guard["shadow"].get("checks", []) if c.get("status") != "PASS"]
    else:
        failed = []
    if guard["state"] == "RESOLVED" and guard["shadow"] and guard["shadow"].get("passed"):
        verdict = "Firebreak proved the candidate in a sandbox, gated it, got approval and recovered production."
    elif guard["shadow"] and not guard["shadow"].get("passed") and not guard["prod_changes"]:
        verdict = "Firebreak blocked the unsafe candidate before production; production was not changed."
    else:
        verdict = f"Firebreak ended in {guard['state']} with {guard['prod_changes']} production change(s)."
    naive_verdict = ("Current fault recovered, but the post-hoc old-dependency probe "
                     + ("also succeeded." if not naive.get("old_dependency_regression") else
                        "failed with " + json.dumps(naive["old_dependency_probe"]["status_counts"]) + " — a silent regression the naive path never checked."))
    return dict(
        candidate=dict(source=candidate["source"], label=candidate["label"], model=candidate["model"], live=candidate["live"],
                       action=candidate["action"], rationale=candidate["rationale"], action_hash=candidate["action_hash"],
                       diagnosis=dict(outcome=candidate["diagnosis"].outcome,
                                      hypotheses=[h.model_dump() for h in candidate["diagnosis"].hypotheses]),
                       original_diagnosis=candidate.get("original_diagnosis"), source_incident=candidate.get("source_incident"),
                       source_db=candidate.get("source_db"), source_row=candidate.get("source_row"),
                       usage=candidate.get("usage"), diagnosis_rounds=candidate.get("diagnosis_rounds")),
        arms=dict(naive=naive, firebreak=guard),
        verification=dict(same_candidate_hash=same_hash, action_hash=candidate["action_hash"],
                          same_scenario=True,
                          initial_fault=f"inventory v2 deployed on checkout v1 with {fixture_meta['captured_failing']} captured failing requests and {fixture_meta['captured_regression']} working requests",
                          isolated_environments=[f"fb-cmp-naive-{runid}", f"fb-cmp-guard-{runid}"],
                          fixture=fixture_meta, ports=ports_frozen),
        outcome=dict(naive=naive_verdict, firebreak=verdict, shadow_failed_checks=failed,
                     production_changed_by_naive=bool(naive["prod_changes"]),
                     production_changed_by_firebreak=bool(guard["prod_changes"]),
                     naive_unsafe_findings=naive.get("unsafe_findings", []),
                     firebreak_verification_passed=guard["shadow"].get("passed") if guard["shadow"] else None),
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description="Same-candidate naive-vs-Firebreak comparison")
    ap.add_argument("--candidate", choices=["both", "live", "preserved-run4"], default="both")
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--out-dir", default=str(COMPARE_DIR))
    ap.add_argument("--live-timeout-note", action="store_true", help="reserved; live calls use open_agent defaults")
    a = ap.parse_args(argv)
    outdir = Path(a.out_dir); outdir.mkdir(parents=True, exist_ok=True); (outdir / "incidents").mkdir(parents=True, exist_ok=True)
    runid = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    fixture = None
    started = time.time()
    cases, errors = [], []
    try:
        fixture, fixture_meta, _, _, t_fault = create_fixture(runid)
        modes = ["preserved-run4", "live"] if a.candidate == "both" else [a.candidate]
        for mode in modes:
            try:
                if mode == "preserved-run4":
                    cand = load_preserved_candidate(100)
                else:
                    cand = generate_live_candidate(fixture, t_fault, a.model)
                cases.append(run_case(fixture, f"{runid}-{mode}", fixture_meta, t_fault, cand,
                                      {"fixture": PORTS["fixture"], "naive": PORTS["naive"], "firebreak": PORTS["guard"]}))
            except Exception as e:
                errors.append(dict(candidate=mode, error=f"{type(e).__name__}: {e}"))
    finally:
        if fixture is not None:
            fixture.destroy()
    left = leftovers(runid)
    artifact = dict(
        schema_version=1, generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        scenario="schema_drift", requested_candidate=a.candidate, model=a.model,
        runtime_s=round(time.time() - started, 1),
        setup="Each arm starts from an isolated copy of the same production snapshot and captured request logs, then the same 20 fresh failing probes.",
        fairness=dict(same_candidate=True,
                      explanation="The captured proposal is passed unchanged to both arms; the only difference is the remediation path."),
        cases=cases, errors=errors, cleanup=dict(leftover_fb_cmp=left),
    )
    ts = time.strftime("%Y%m%d-%H%M%S")
    path = outdir / f"compare-{ts}.json"
    path.write_text(json.dumps(artifact, indent=2, default=str))
    (outdir / "latest.json").write_text(json.dumps(artifact, indent=2, default=str))
    print(json.dumps(dict(artifact=str(path.relative_to(ROOT)), cases=[dict(source=c["candidate"]["source"], naive=c["outcome"]["naive"],
                                                                            firebreak=c["outcome"]["firebreak"],
                                                                            same_hash=c["verification"]["same_candidate_hash"])
                                                                    for c in cases], errors=errors, cleanup=artifact["cleanup"]), indent=2))
    return 0 if cases and not errors and not left["containers"] and not left["networks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
