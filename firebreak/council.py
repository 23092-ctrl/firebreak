"""Role-separated multi-agent council: triage, remediation, and adversarial review.

Each role has its own system prompt, output contract and trace identity. Roles cannot execute
actions: the deterministic engine still owns evidence checks, shadow replay, policy gate and approval.
The reviewer can request a bounded revision before a candidate reaches the sandbox; if the reviewer
is unavailable, the candidate proceeds with the gap recorded and the deterministic gates intact.
"""
from __future__ import annotations

import json

from .agents import Context, Diagnosis, Proposal, ReviewVerdict
from .open_agent import BASE, MODEL, PROVIDER, OpenModelAgent


class CouncilAgent:
    def __init__(self, provider=PROVIDER, model=MODEL, base=BASE, max_review_rounds: int = 2):
        if not 1 <= int(max_review_rounds) <= 3:
            raise ValueError("max_review_rounds must be between 1 and 3")
        self.model = model
        self.name = f"council:{model}"
        self.max_review_rounds = int(max_review_rounds)
        self.roles = dict(diagnosis="triage", remediation="remediation", review="reviewer")
        self.triage = OpenModelAgent(provider, model, base, role="triage")
        self.remediation = OpenModelAgent(provider, model, base, role="remediation")
        self.reviewer = OpenModelAgent(provider, model, base, role="reviewer")
        self._pending: list[dict] = []
        self._own_degraded: list[str] = []
        self.usage = dict(calls=0, seconds=0.0, out_tokens=0, degraded=[], roles={})
        self.last_diagnosis = dict(agent=self.name, fallback=False, reason=None, role="triage")
        self.last_proposal = dict(agent=self.name, fallback=False, reason=None, role="remediation")

    def _children(self):
        return {"triage": self.triage, "remediation": self.remediation, "reviewer": self.reviewer}

    def _sync_usage(self):
        roles = {}
        for role, child in self._children().items():
            roles[role] = dict(calls=child.usage.get("calls", 0), seconds=round(child.usage.get("seconds", 0.0), 2),
                               out_tokens=child.usage.get("out_tokens", 0),
                               degraded=list(child.usage.get("degraded", [])))
        degraded = list(self._own_degraded)
        for role, data in roles.items():
            degraded.extend(f"{role}: {item}" for item in data["degraded"] if f"{role}: {item}" not in degraded)
        self.usage = dict(calls=sum(r["calls"] for r in roles.values()),
                          seconds=round(sum(r["seconds"] for r in roles.values()), 2),
                          out_tokens=sum(r["out_tokens"] for r in roles.values()),
                          degraded=degraded, roles=roles)

    def _drain(self, child):
        self._pending.extend(child.drain_trace())
        self._sync_usage()

    def drain_trace(self):
        trace, self._pending = self._pending, []
        return trace

    def _record_review(self, *, round_: int, action: str, verdict: dict | None = None,
                       reason: str | None = None, blocking: bool = False):
        event = dict(event="agent_review", role="reviewer", round=round_, action=action,
                     blocking=blocking, agent=self.reviewer.name)
        if verdict is not None:
            event.update(decision=verdict.get("decision"), summary=verdict.get("summary"),
                         findings=[] if action == "ACCEPT" else (verdict.get("findings") or []))
        if reason:
            event["reason"] = reason[:240]
        self._pending.append(event)

    def diagnose(self, ctx: Context, feedback: str | None = None) -> Diagnosis:
        dx = self.triage.diagnose(ctx, feedback)
        self._drain(self.triage)
        self.last_diagnosis = dict(self.triage.last_diagnosis, role="triage")
        return dx

    def propose(self, ctx: Context, dx: Diagnosis) -> Proposal | None:
        feedback = None
        last_verdict = None
        review_round = 0
        for round_ in range(1, self.max_review_rounds + 1):
            review_round = round_
            if feedback:
                self._pending.append(dict(event="agent_revised", role="remediation", round=round_, action="REVISED"))
            prop = self.remediation.propose(ctx, dx, feedback=feedback)
            origin = dict(self.remediation.last_proposal)
            self._drain(self.remediation)
            if prop is None:
                self.last_proposal = dict(origin, role="remediation")
                return None
            verdict, available = None, True
            try:
                verdict = self.reviewer.review(ctx, dx, prop)
                self._drain(self.reviewer)
            except Exception as e:
                reason = f"{type(e).__name__}: {e}"[:200]
                self._own_degraded.append(f"reviewer unavailable: {reason}")
                self._drain(self.reviewer)
                self._record_review(round_=round_, action="UNAVAILABLE", reason=reason, blocking=False)
                self._sync_usage()
                available = False
            if not available:
                self.last_proposal = dict(origin, role="remediation",
                                          review=dict(action="UNAVAILABLE", rounds=round_))
                return prop
            dv = verdict.model_dump()
            last_verdict = dv
            blocking = verdict.decision == "REVISE" and any(f.severity == "high" for f in verdict.findings)
            if not blocking:
                self._record_review(round_=round_, action="ACCEPT", verdict=dv, blocking=False)
                self._sync_usage()
                self.last_proposal = dict(origin, role="remediation",
                                          review=dict(action="ACCEPT", rounds=round_, summary=verdict.summary))
                return prop
            self._record_review(round_=round_, action="REVISE", verdict=dv, blocking=True)
            self._sync_usage()
            findings = "; ".join(f"{f.code} ({f.severity}): {f.detail}" for f in verdict.findings if f.severity == "high")
            feedback = (f"Round {round_} reviewer summary: {verdict.summary}. High-severity findings: {findings}. "
                        f"Do not repeat the rejected proposal: {json.dumps(prop.action)}")
        self._record_review(round_=review_round, action="EXHAUSTED",
                            verdict=last_verdict, blocking=True,
                            reason=f"no acceptable proposal after {self.max_review_rounds} review round(s)")
        self._sync_usage()
        self.last_proposal = dict(agent=self.remediation.name, fallback=False, reason=None, role="remediation",
                                  review=dict(action="EXHAUSTED", rounds=review_round))
        return None
