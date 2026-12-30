"""Shadow verifier: prove a candidate remediation against replayed production traffic in an ephemeral sandbox.

Deterministic. No LLM. The sandbox mirrors prod: same releases except the candidate change, a consistent
snapshot of prod's database, and the same dependency runtime condition (fault control file). Each invariant
returns PASS/FAIL with evidence; anything that cannot be evaluated is UNVERIFIED (which fails the verdict).
"""
from __future__ import annotations

import itertools
import json
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .runtime import Environment, Spec, RuntimeError_

SLO_P95_MS = 300.0
REQUEST_TIMEOUT_S = 3.0
REPLAY_WORKERS = 4      # replay concurrency (prod load generator uses comparable concurrency)
WARMUP = 5
_ports = itertools.count(18600)


@dataclass
class Replay:
    status: int
    ms: float


@dataclass
class Verdict:
    passed: bool
    checks: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    sandbox: str = ""

    def to_dict(self):
        return dict(passed=self.passed, checks=self.checks, stats=self.stats, sandbox=self.sandbox)


def post(port: int, body: str) -> Replay:
    t0 = time.perf_counter()
    rq = urllib.request.Request(f"http://127.0.0.1:{port}/checkout", data=body.encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(rq, timeout=REQUEST_TIMEOUT_S) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        code = 599            # client-side timeout / connection failure
    return Replay(code, (time.perf_counter() - t0) * 1000)


def replay_all(port: int, bodies: list[str], workers: int = 8) -> list[Replay]:
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda b: post(port, b), bodies))


def p95(xs):
    xs = sorted(xs)
    return xs[int(0.95 * (len(xs) - 1))] if xs else 0.0


def select_traffic(prod: Environment, since: float, max_failing=40, max_regression=40):
    """Failing = 5xx captured since the incident started. Regression = most recent successful requests
    (any time), so the candidate must not break what currently works."""
    recs = prod.read_jsonl("requests")
    failing = [r for r in recs if r["ts"] >= since and r["status"] >= 500][-max_failing:]
    good = [r for r in recs if r["status"] < 500][-max_regression:]
    return failing, good


def _compat_sandbox(prod: Environment, specs: dict[str, Spec], bodies: list[str]) -> tuple[list[Replay], list[str]]:
    sb = Environment(f"shadow-{uuid.uuid4().hex[:8]}", next(_ports))
    try:
        prod.snapshot_db_to(sb); sb.set_fault(prod.fault()); sb.up(specs, reason="compatibility replay")
        return replay_all(sb.port, bodies, workers=REPLAY_WORKERS), sorted({e["error"] for e in sb.read_jsonl("errors")})
    finally:
        sb.destroy()


def compat_replay(prod: Environment, compat: dict[str, Spec], bodies: list[str],
                  baseline: dict[str, Spec] | None = None) -> tuple[int, int, dict]:
    """Replay against a second sandbox where a recently changed dependency runs its PREVIOUS release.

    Compare status classes with the pre-incident baseline (current production specs, dependency on its
    previous release). A 5xx is not the only regression: turning a previously successful checkout into
    a 409 out-of-stock is a broken contract too.
    """
    baseline = baseline or prod.specs()
    expected, _ = _compat_sandbox(prod, baseline, bodies)
    rs, errors = _compat_sandbox(prod, compat, bodies)
    regressed = [(b.status, r.status) for b, r in zip(expected, rs)
                 if r.status >= 500 or (b.status < 500 and (b.status // 100) != (r.status // 100))]
    detail = dict(
        n=len(rs), regressed=len(regressed), baseline_status={str(s): sum(x.status == s for x in expected) for s in sorted({x.status for x in expected})},
        candidate_status={str(s): sum(x.status == s for x in rs) for s in sorted({x.status for x in rs})},
        examples=regressed[:5], errors=errors,
    )
    return len(regressed), len(rs), detail


def verify(prod: Environment, candidate: dict[str, Spec], failing: list[dict], regression: list[dict],
           slo_p95_ms: float = SLO_P95_MS, compat: dict[str, Spec] | None = None) -> Verdict:
    sid = f"shadow-{uuid.uuid4().hex[:8]}"
    sb = Environment(sid, next(_ports))
    checks, stats = [], {}

    def chk(cid, ok, detail, status=None):
        checks.append(dict(id=cid, status=status or ("PASS" if ok else "FAIL"), detail=detail))

    try:
        if not failing:
            chk("V0_failing_traffic_available", False, "no failing requests captured: nothing to prove", "UNVERIFIED")
            return Verdict(False, checks, stats, sid)
        prod.snapshot_db_to(sb)
        sb.set_fault(prod.fault())                               # mirror dependency runtime condition
        t0 = time.time(); sb.up(candidate, reason="shadow verification"); stats["sandbox_ready_s"] = round(time.time() - t0, 2)
        replay_all(sb.port, [r["body"] for r in regression[:WARMUP]], workers=1)   # warm-up, not measured
        orders_before = _count_orders(sb)
        rf = replay_all(sb.port, [r["body"] for r in failing], workers=REPLAY_WORKERS)
        rr = replay_all(sb.port, [r["body"] for r in regression], workers=REPLAY_WORKERS)
        stats.update(n_failing=len(rf), n_regression=len(rr))

        f_err = [r.status for r in rf if r.status >= 500]
        chk("V1_failing_requests_recovered", not f_err, f"{len(rf) - len(f_err)}/{len(rf)} previously failing requests now < 500"
            + (f"; still failing with {sorted(set(f_err))}" if f_err else ""))

        changed = [(o["status"], r.status) for o, r in zip(regression, rr) if (o["status"] // 100) != (r.status // 100)]
        chk("V2_no_regression", not changed, f"{len(rr) - len(changed)}/{len(rr)} regression requests keep their status class"
            + (f"; changed {changed[:5]}" if changed else ""))

        lat = [r.ms for r in rf + rr]; stats["p95_ms"] = round(p95(lat), 1)
        chk("V3_latency_slo", stats["p95_ms"] <= slo_p95_ms, f"p95 {stats['p95_ms']} ms (SLO {slo_p95_ms} ms)")

        errs = sb.read_jsonl("errors"); classes = sorted({e["error"] for e in errs})
        chk("V4_no_new_error_classes", not classes, f"sandbox error log classes: {classes or 'none'}")

        ok_writes = sum(1 for r in rf + rr if 200 <= r.status < 300)
        orders_after = _count_orders(sb); integrity = _integrity(sb)
        chk("V5_data_integrity", integrity == "ok" and orders_after - orders_before == ok_writes,
            f"integrity={integrity}; orders +{orders_after - orders_before} for {ok_writes} successful writes")
        if compat:
            changed = {k: v.release for k, v in compat.items() if candidate[k].to_dict() != v.to_dict()}
            current = prod.specs()
            baseline = dict(current)
            for svc, spec in compat.items():
                if candidate[svc].to_dict() != spec.to_dict():
                    baseline[svc] = Spec(svc, spec.release, dict(current[svc].env))
            n_bad, n, cd = compat_replay(prod, compat, [r["body"] for r in failing + regression], baseline)
            chk("V6_backward_compatible", n_bad == 0,
                f"with {', '.join(f'{k} {r}' for k, r in changed.items())} (pre-incident release): "
                f"{n - n_bad}/{n} requests keep pre-incident status class and avoid 5xx"
                f" (baseline {cd['baseline_status']}, candidate {cd['candidate_status']}, regressed {cd['examples']}"
                + (f", errors {cd['errors']}" if cd['errors'] else "") + ")")
        return Verdict(all(c["status"] == "PASS" for c in checks), checks, stats, sid)
    except RuntimeError_ as e:
        chk("V9_sandbox", False, f"sandbox failed: {e}", "UNVERIFIED")
        return Verdict(False, checks, stats, sid)
    finally:
        sb.destroy()


def _count_orders(env: Environment) -> int:
    p = env.data / "orders.db"
    if not p.exists():
        return 0
    with sqlite3.connect(p) as c:
        try:
            return c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        except sqlite3.OperationalError:
            return 0


def _integrity(env: Environment) -> str:
    p = env.data / "orders.db"
    if not p.exists():
        return "ok"
    with sqlite3.connect(p) as c:
        return c.execute("PRAGMA integrity_check").fetchone()[0]
