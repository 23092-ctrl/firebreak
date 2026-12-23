"""Deterministic telemetry: SLO detection, error clustering, deploy history. Raw logs never go to an LLM;
agents get these summaries through tools."""
from __future__ import annotations

import time
from collections import Counter, defaultdict

from .runtime import Environment

SLO_ERROR_RATE = 0.05
SLO_P95_MS = 300.0
MIN_REQUESTS = 10


def window(recs, since, until):
    return [r for r in recs if since <= r["ts"] < until]


def slo_status(env: Environment, window_s: float = 30.0, now: float | None = None) -> dict:
    now = now or time.time()
    reqs = window(env.read_jsonl("requests"), now - window_s, now)
    n = len(reqs)
    if n < MIN_REQUESTS:
        return dict(state="INSUFFICIENT_DATA", n=n, window_s=window_s)
    err = sum(r["status"] >= 500 for r in reqs) / n
    lat = sorted(r["ms"] for r in reqs); p95 = lat[int(0.95 * (n - 1))]
    breaches = [b for b, bad in (("error_rate", err > SLO_ERROR_RATE), ("latency_p95", p95 > SLO_P95_MS)) if bad]
    return dict(state="BREACH" if breaches else "OK", breaches=breaches, n=n, error_rate=round(err, 3), p95_ms=round(p95, 1),
                status_counts=dict(Counter(str(r["status"]) for r in reqs)), window_s=window_s)


def incident_start(env: Environment, lookback_s: float = 600.0) -> float | None:
    """Timestamp of the earliest 5xx after the last success-only stretch: walk back from the newest request
    while the failure run continues (successes interleaved with failures do not end the incident)."""
    reqs = [r for r in env.read_jsonl("requests") if r["ts"] >= time.time() - lookback_s]
    start, quiet = None, 0
    for r in reversed(reqs):
        if r["status"] >= 500:
            start, quiet = r["ts"], 0
        else:
            quiet += 1
            if quiet >= MIN_REQUESTS and start:      # 10 consecutive successes before the run = incident boundary
                break
    return start


def error_clusters(env: Environment, since: float) -> list[dict]:
    groups: dict[tuple, dict] = defaultdict(lambda: dict(count=0, first_seen=None, last_seen=None, sample=""))
    for e in env.read_jsonl("errors"):
        if e["ts"] < since:
            continue
        key = (e["error"], e.get("file", "-"), e.get("line", "-"), e.get("function", "-"), e.get("release", "-"))
        g = groups[key]; g["count"] += 1; g["sample"] = g["sample"] or e.get("message", "")[:160]
        g["first_seen"] = g["first_seen"] or e["ts"]; g["last_seen"] = e["ts"]
    out = [dict(error=k[0], file=k[1], line=k[2], function=k[3], release=k[4], **v) for k, v in groups.items()]
    return sorted(out, key=lambda g: -g["count"])


def deploy_history(env: Environment, limit: int = 10) -> list[dict]:
    return [dict(ts=h["ts"], action=h["action"], service=h.get("service"), release=h.get("release"), env=h.get("env"),
                 previous=h.get("previous"), actor=h.get("actor"), reason=h.get("reason"))
            for h in env.state()["history"][-limit:]]
