"""Evidence-based routing between bounded deterministic specialists and the Firebreak Council.

The router is deterministic and reads only the already-computed incident digest (live telemetry,
deploy history, dependency probe and source facts). It never sees the scenario label, model output,
or ground truth. High-confidence, low-risk patterns use a no-model specialist; everything else
goes to the three-role Council. The engine's evidence check, shadow replay, policy gate and human
approval still decide whether any proposed action is allowed.
"""
from __future__ import annotations

from .agents import Context, Diagnosis, Proposal, RuleAgent
from .council import CouncilAgent
from .open_agent import BASE, MODEL, PROVIDER


def choose_route(dg: dict) -> dict:
    """Choose a route from the incident digest alone, with the evidence that justified it."""
    clusters = dg.get("error_clusters") or []
    own_deploys = dg.get("checkout_deploys_in_window") or []
    if own_deploys and clusters:
        latest = own_deploys[-1]
        release = latest.get("release")
        if latest.get("previous") and any(
            c.get("release") == release and float(c.get("share") or 0) >= 0.5 for c in clusters
        ):
            return dict(route="fast_rollback", specialist="rules",
                        reason=f"checkout release {release} matches the dominant error cluster and has a prior release",
                        evidence=dict(release=release, previous=latest.get("previous"),
                                      error_share=max(float(c.get("share") or 0) for c in clusters
                                                      if c.get("release") == release)))
    probe = dg.get("dependency_probe") or {}
    latency = dg.get("latency") or {}
    contract = dg.get("contract") or {}
    if (latency.get("probe_exceeds_timeout") and probe.get("ok") and not contract.get("missing_keys")
            and not dg.get("dependency_deploys_in_window")):
        return dict(route="fast_latency", specialist="rules",
                    reason="dependency probe exceeds checkout timeout while response keys match the active contract",
                    evidence=dict(probe_latency_ms=probe.get("latency_ms"),
                                  checkout_timeout_s=latency.get("checkout_timeout_s"),
                                  objective_p95_ms=latency.get("latency_objective_p95_ms")))
    missing = contract.get("missing_keys") or []
    if missing:
        reason = f"contract keys missing ({', '.join(missing[:4])}): requires source-aware remediation"
    elif dg.get("dependency_deploys_in_window"):
        reason = "dependency release in the window requires contract-aware review"
    else:
        reason = "no high-confidence fast-path signature; using full council"
    return dict(route="council", specialist="council", reason=reason,
                evidence=dict(missing_keys=missing,
                              dependency_deploys=len(dg.get("dependency_deploys_in_window") or [])))


class RoutedAgent:
    """Adaptive incident agent: fast deterministic specialist for clear signatures, else Council."""

    def __init__(self, provider=PROVIDER, model=MODEL, base=BASE, max_review_rounds: int = 2,
                 rule_agent=None):
        self.provider, self.model, self.base = provider, model, base
        self.name = f"routed:{model}"
        self.max_review_rounds = int(max_review_rounds)
        self.rule = rule_agent or RuleAgent()
        self.council: CouncilAgent | None = None
        self._pending: list[dict] = []
        self._route: dict | None = None
        self.last_route = None
        self.last_diagnosis = dict(agent=self.name, fallback=False, reason=None)
        self.last_proposal = dict(agent=self.name, fallback=False, reason=None)
        self.usage = dict(calls=0, seconds=0.0, out_tokens=0, degraded=[], roles={})

    def _council(self) -> CouncilAgent:
        if self.council is None:
            self.council = CouncilAgent(self.provider, self.model, self.base, self.max_review_rounds)
        return self.council

    def _sync_usage(self):
        if self.council is None:
            self.usage = dict(calls=0, seconds=0.0, out_tokens=0, degraded=[], roles={})
            return
        u = self.council.usage
        self.usage = dict(
            calls=int(u.get("calls", 0)), seconds=round(float(u.get("seconds", 0.0)), 2),
            out_tokens=int(u.get("out_tokens", 0)), degraded=list(u.get("degraded", [])),
            roles={k: dict(v) for k, v in (u.get("roles") or {}).items()},
        )

    def _choose(self, ctx: Context, *, feedback: str | None = None) -> dict:
        if self._route is None:
            dg = getattr(ctx, "digest", None) or {}
            self._route = choose_route(dg)
            self.last_route = dict(self._route)
            self._pending.append(dict(event="agent_route", router="deterministic-evidence-router",
                                      route=self._route["route"], specialist=self._route["specialist"],
                                      reason=self._route["reason"], evidence=self._route["evidence"]))
        elif feedback and self._route["route"].startswith("fast_"):
            old = self._route["route"]
            self._route = dict(route="council", specialist="council",
                               reason=f"fast specialist rejected by evidence check: {feedback[:180]}",
                               evidence=self._route.get("evidence") or {})
            self.last_route = dict(self._route)
            self._pending.append(dict(event="agent_route", router="deterministic-evidence-router",
                                      action="escalated", previous=old, route="council",
                                      specialist="council", reason=self._route["reason"],
                                      evidence=self._route["evidence"]))
        return self._route

    def _record(self, event: str, **fields):
        self._pending.append(dict(event=event, **fields))

    def diagnose(self, ctx: Context, feedback: str | None = None) -> Diagnosis:
        route = self._choose(ctx, feedback=feedback)
        if route["route"].startswith("fast_"):
            dx = self.rule.diagnose(ctx, feedback) if feedback else self.rule.diagnose(ctx)
            if dx.outcome == "INSUFFICIENT_EVIDENCE" or not dx.hypotheses:
                old = route["route"]
                self._route = dict(route="council", specialist="council",
                                   reason=f"fast specialist found no supported diagnosis ({old})",
                                   evidence=route["evidence"])
                self.last_route = dict(self._route)
                self._record("agent_route", router="deterministic-evidence-router", action="escalated",
                             previous=old, route="council", specialist="council",
                             reason=self._route["reason"], evidence=self._route["evidence"])
                dx = self._council().diagnose(ctx, feedback)
                self.last_diagnosis = dict(self.council.last_diagnosis, route="council", router=self.name)
                return dx
            self.last_diagnosis = dict(agent=f"router({route['route']})->rules", fallback=False,
                                       reason=None, route=route["route"], router=self.name)
            return dx
        dx = self._council().diagnose(ctx, feedback)
        self.last_diagnosis = dict(self.council.last_diagnosis, route="council", router=self.name)
        return dx

    def propose(self, ctx: Context, dx: Diagnosis) -> Proposal | None:
        route = self._choose(ctx)
        if route["route"].startswith("fast_"):
            prop = self.rule.propose(ctx, dx)
            if prop is not None:
                self.last_proposal = dict(agent=f"router({route['route']})->rules", fallback=False,
                                          reason=None, route=route["route"], router=self.name)
                return prop
            old = route["route"]
            self._route = dict(route="council", specialist="council",
                               reason=f"fast specialist returned no proposal ({old})",
                               evidence=route["evidence"])
            self.last_route = dict(self._route)
            self._record("agent_route", router="deterministic-evidence-router", action="escalated",
                         previous=old, route="council", specialist="council", reason=self._route["reason"])
        prop = self._council().propose(ctx, dx)
        self.last_proposal = dict(self.council.last_proposal, route="council", router=self.name)
        return prop

    def drain_trace(self):
        trace, self._pending = self._pending, []
        if self.council is not None:
            trace.extend(self.council.drain_trace())
        self._sync_usage()
        return trace
