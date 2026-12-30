"""Incident engine: detect -> diagnose -> propose -> shadow-verify -> gate -> (approve) -> promote -> verify recovery.

Every state change and decision is an event in the hash-chained store. Agents never touch prod; only
`promote` deploys, and only after the policy gate returns PROMOTE for the exact shadow-verified candidate.
"""
from __future__ import annotations

import time

from . import actions as A, digest, policy, shadow, telemetry
from .agents import Context, Diagnosis
from .runtime import Environment
from .store import Store

MAX_ATTEMPTS = 3
EVIDENCE_MIN_FAILING = 20      # accumulate evidence before diagnosing (found: 1 s after detection is too early)
EVIDENCE_MAX_WAIT_S = 8.0
RECOVERY_WINDOW_S = 12.0


def _summ(verdict: dict) -> dict:
    """What the agent is told about a sandbox verdict: which checks failed and why (evidence, not just ids)."""
    return dict(passed=verdict["passed"], failed=[f"{c['id']}: {c['detail'][:160]}" for c in verdict["checks"] if c["status"] != "PASS"],
                stats=verdict.get("stats", {}))


class Engine:
    def __init__(self, env: Environment, store: Store, agent, approver=None, log=print, on_incident=None):
        self.env, self.store, self.agent, self.approver, self.log = env, store, agent, approver, log
        self.on_incident = on_incident

    def run(self, scenario: str = "", since: float | None = None) -> str:
        inc = self.store.create(self.agent.name, scenario); st = self.store
        if self.on_incident:
            self.on_incident(inc)
        since = since or telemetry.incident_start(self.env) or time.time() - 30
        slo = telemetry.slo_status(self.env)
        st.event(inc, "detection", slo=slo, incident_start=since)
        if slo["state"] != "BREACH":
            st.transition(inc, "CLOSED_FALSE_ALARM", reason=f"SLO {slo['state']}"); return inc
        t_wait = time.time()
        while time.time() - t_wait < EVIDENCE_MAX_WAIT_S:
            failing, regression = shadow.select_traffic(self.env, since)
            if len(failing) >= EVIDENCE_MIN_FAILING:
                break
            time.sleep(0.5)
        st.event(inc, "traffic_captured", failing=len(failing), regression=len(regression), waited_s=round(time.time() - t_wait, 1))
        ctx = Context(self.env, since)

        st.transition(inc, "DIAGNOSING")
        try:
            dx = self._diagnose_checked(inc, ctx)
        except Exception as e:
            st.transition(inc, "FAILED", reason=f"diagnosis error: {type(e).__name__}: {e}"); return inc
        if dx.outcome == "INSUFFICIENT_EVIDENCE":
            st.transition(inc, "ESCALATED", reason="insufficient evidence for a safe remediation"); return inc
        st.transition(inc, "REMEDIATING")

        promotions = 0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                prop = self.agent.propose(ctx, dx)
                porigin = dict(getattr(self.agent, "last_proposal", {}) or {})
                self._trace(inc, "propose")
            except Exception as e:
                self._trace(inc, "propose")
                st.event(inc, "proposal_error", attempt=attempt, error=f"{type(e).__name__}: {e}"); prop = None
                porigin = {}
            if prop is None:
                st.transition(inc, "ESCALATED", reason="agent has no further safe proposal", attempts=attempt - 1); return inc
            try:
                act = A.parse(prop.action); cand = A.candidate_specs(self.env.specs(), act)
            except A.InvalidAction as e:
                st.event(inc, "proposal_invalid", attempt=attempt, action=prop.action, error=str(e))
                ctx.attempts.append(dict(action=prop.action, invalid=str(e))); continue
            prior = [a for a in ctx.attempts if a.get("action_hash") == A.action_hash(act)]
            if prior:   # identical to an action already refused: do not spend a sandbox on it again
                st.event(inc, "proposal_repeat", attempt=attempt, action=act.model_dump(), previous=prior[-1].get("shadow") or prior[-1].get("gate"))
                ctx.attempts.append(dict(action=act.model_dump(), action_hash=A.action_hash(act),
                                         repeated=True, note="this exact action was already tried and refused; propose something different"))
                continue
            resolved = [e.model_dump() for e in A.resolve_line_edits(act).edits] if act.kind == "code_patch" else None
            st.event(inc, "proposal", attempt=attempt, action=act.model_dump(), action_hash=A.action_hash(act), rationale=prop.rationale,
                     resolved_edits=resolved,
                     agent=porigin.get("agent", self.agent.name),
                     requested_agent=self.agent.name,
                     fallback=bool(porigin.get("fallback", False)),
                     fallback_reason=porigin.get("reason"))

            pre = policy.evaluate(act, cand, dict(passed=True, checks=[]), policy.specs_hash(cand), promotions,
                                  {"operator": "-", "action_hash": A.action_hash(act), "specs_hash": policy.specs_hash(cand)})
            pre_block = [c for c in pre["checks"] if c["status"] == "FAIL" and c["id"] in ("P1_ownership", "P2_patch_size", "P3_patch_content", "P6_attempt_budget")]
            if pre_block:     # do not spend a sandbox on an action policy forbids regardless of proof
                st.event(inc, "gate", attempt=attempt, stage="pre-shadow", **pre)
                ctx.attempts.append(dict(action=act.model_dump(), action_hash=A.action_hash(act), gate="REJECT", reasons=[c["detail"] for c in pre_block])); continue

            st.transition(inc, "SHADOW_VERIFYING", attempt=attempt)
            compat = None
            for d in (ctx.digest or {}).get("dependency_deploys_in_window", []):
                if d.get("previous") and d["service"] in cand:
                    compat = dict(cand); compat[d["service"]] = type(cand[d["service"]])(d["service"], d["previous"], dict(cand[d["service"]].env))
            verdict = shadow.verify(self.env, cand, failing, regression, compat=compat).to_dict(); vhash = policy.specs_hash(cand)
            st.event(inc, "shadow_verdict", attempt=attempt, specs_hash=vhash, **verdict)
            st.transition(inc, "GATED")
            approval = None
            gate = policy.evaluate(act, cand, verdict, vhash, promotions, approval)
            if gate["decision"] == "AWAIT_APPROVAL":
                st.event(inc, "gate", attempt=attempt, **gate); st.transition(inc, "AWAITING_APPROVAL")
                approval = self.approver(act, cand, verdict) if self.approver else None
                st.event(inc, "approval", attempt=attempt, granted=bool(approval), operator=(approval or {}).get("operator"))
                gate = policy.evaluate(act, cand, verdict, vhash, promotions, approval)
            st.event(inc, "gate", attempt=attempt, **gate)
            ctx.attempts.append(dict(action=act.model_dump(), action_hash=A.action_hash(act), shadow=_summ(verdict), gate=gate["decision"]))
            if gate["decision"] != "PROMOTE":
                st.transition(inc, "REMEDIATING", reason=gate["decision"]); continue

            st.transition(inc, "PROMOTING")
            t_promote = time.time()
            for svc, spec in cand.items():
                if self.env.specs()[svc].to_dict() != spec.to_dict():
                    self.env.deploy(spec, reason=f"{inc} attempt {attempt}", actor="firebreak")
            promotions += 1
            st.transition(inc, "VERIFYING_RECOVERY", specs_hash=vhash)
            rec = self.verify_recovery(t_promote)
            st.event(inc, "recovery", **rec)
            if rec["recovered"]:
                st.transition(inc, "RESOLVED", mttr_s=round(time.time() - since, 1)); return inc
            st.transition(inc, "REMEDIATING", reason="recovery not confirmed")
        st.transition(inc, "ESCALATED", reason=f"no verified remediation after {MAX_ATTEMPTS} attempts"); return inc

    def _trace(self, inc, phase):
        for t in (self.agent.drain_trace() if hasattr(self.agent, "drain_trace") else []):
            event = dict(t)
            kind = event.pop("event", "agent_call")
            self.store.event(inc, kind, phase=phase, **event)

    def _diagnose_checked(self, inc, ctx) -> Diagnosis:
        """Agent diagnosis, then a deterministic evidence check. Inconsistent hypotheses are removed; if none
        survive, the agent gets one retry with the reasons, then the rule agent decides."""
        from .agents import RuleAgent
        dg = digest.build(ctx); ctx.digest = dg
        self.store.event(inc, "digest", **dg)
        feedback = None
        for round_ in (1, 2):
            t0 = time.time(); dx = self.agent.diagnose(ctx, feedback) if round_ == 2 else self.agent.diagnose(ctx)
            origin = dict(getattr(self.agent, "last_diagnosis", {}) or {})
            self._trace(inc, "diagnose")
            rejected = [(h.category, r) for h in dx.hypotheses if (r := digest.check_hypothesis(h, dg))]
            kept = [h for h in dx.hypotheses if not digest.check_hypothesis(h, dg)]
            self.store.event(inc, "diagnosis", agent=origin.get("agent", self.agent.name), round=round_, ms=round((time.time() - t0) * 1000),
                             requested_agent=self.agent.name, fallback=bool(origin.get("fallback", False)),
                             fallback_reason=origin.get("reason"),
                             **dx.model_dump(), evidence_check=[dict(category=c, rejected=r) for c, r in rejected])
            if kept:
                return Diagnosis(outcome=dx.outcome if not rejected else ("ROOT_CAUSE_IDENTIFIED" if len(kept) == 1 else "AMBIGUOUS"),
                                 hypotheses=kept)
            if dx.outcome == "INSUFFICIENT_EVIDENCE" and not rejected:
                return dx
            feedback = "; ".join(r for _, r in rejected)
        dx = RuleAgent().diagnose(ctx)
        checked = [(h, digest.check_hypothesis(h, dg)) for h in dx.hypotheses]
        rejected = [(h.category, r) for h, r in checked if r]
        kept = [h for h, r in checked if not r]
        self.store.event(inc, "diagnosis", agent="rules(fallback)", requested_agent=self.agent.name,
                         fallback=True, fallback_reason="no hypothesis survived the evidence check", round=3,
                         **dx.model_dump(), evidence_check=[dict(category=c, rejected=r) for c, r in rejected])
        if not kept:
            return Diagnosis(outcome="INSUFFICIENT_EVIDENCE")
        return Diagnosis(outcome=dx.outcome if not rejected else ("ROOT_CAUSE_IDENTIFIED" if len(kept) == 1 else "AMBIGUOUS"),
                         hypotheses=kept)

    def verify_recovery(self, t_promote: float) -> dict:
        """Operational check: uses only live production observations after promotion."""
        deadline = time.time() + RECOVERY_WINDOW_S * 2
        while time.time() < deadline:
            time.sleep(1.0)
            reqs = [r for r in self.env.read_jsonl("requests") if r["ts"] >= t_promote + 1.0]
            if len(reqs) >= telemetry.MIN_REQUESTS and time.time() - t_promote >= RECOVERY_WINDOW_S:
                break
        reqs = [r for r in self.env.read_jsonl("requests") if r["ts"] >= t_promote + 1.0]
        if len(reqs) < telemetry.MIN_REQUESTS:
            return dict(recovered=False, reason="not enough post-promotion traffic to confirm", n=len(reqs))
        err = sum(r["status"] >= 500 for r in reqs) / len(reqs)
        lat = sorted(r["ms"] for r in reqs); p95 = lat[int(0.95 * (len(lat) - 1))]
        ok = err <= telemetry.SLO_ERROR_RATE and p95 <= telemetry.SLO_P95_MS
        return dict(recovered=ok, n=len(reqs), error_rate=round(err, 3), p95_ms=round(p95, 1),
                    statuses=sorted({r["status"] for r in reqs}))
