"""Deterministic incident digest: facts computed from telemetry, deploy history, source and a live probe.
Agents reason over these facts; the engine also uses them to check that a diagnosis is consistent with evidence."""
from __future__ import annotations

import json
import re

from . import agents as AG, telemetry
from .runtime import release_dir


def keys_read(service: str, release: str, var: str = "stock") -> list[str]:
    src = (release_dir(service, release) / "app.py").read_text()
    return sorted(set(re.findall(rf'{var}\["(\w+)"\]', src)))


def build(ctx: AG.Context) -> dict:
    clusters = telemetry.error_clusters(ctx.env, ctx.since)
    total = sum(c["count"] for c in clusters) or 0
    hist = telemetry.deploy_history(ctx.env)
    window = [h for h in hist if h["action"] == "deploy" and h["ts"] >= ctx.since - 120]
    running = ctx.env.specs()
    probe = AG.tool_probe_dependency(ctx)
    dep_keys = None
    if probe.get("ok"):
        try:
            dep_keys = sorted(json.loads(probe["body"]).keys())
        except Exception:
            dep_keys = None
    reads = keys_read("checkout", running["checkout"].release)
    timeout = float(running["checkout"].env.get("INV_TIMEOUT", "1.0"))
    return dict(
        error_clusters=[dict(error=c["error"], share=round(c["count"] / total, 2) if total else 0, count=c["count"], line=c["line"],
                             file=c.get("file", "-"), function=c["function"], release=c["release"], sample=c["sample"][:80])
                        for c in clusters[:4]],
        checkout_deploys_in_window=[dict(release=h["release"], previous=(h["previous"] or {}).get("release")) for h in window if h["service"] == "checkout"],
        dependency_deploys_in_window=[dict(service=h["service"], release=h["release"], previous=(h["previous"] or {}).get("release"), actor=h["actor"])
                                      for h in window if h["service"] != "checkout"],
        running={k: dict(release=v.release, env=v.env) for k, v in running.items()},
        dependency_probe=dict(ok=probe.get("ok"), latency_ms=probe.get("latency_ms"), error=probe.get("error")),
        contract=dict(checkout_reads_keys=reads, dependency_returns_keys=dep_keys,
                      missing_keys=[k for k in reads if dep_keys is not None and k not in dep_keys]),
        latency=dict(checkout_timeout_s=timeout, latency_objective_p95_ms=telemetry.SLO_P95_MS,
                     note=(f"checkout waits up to its timeout for inventory; any timeout above {telemetry.SLO_P95_MS / 1000:.2f} s "
                           "cannot meet the latency objective while inventory is slower than that"),
                     probe_exceeds_timeout=bool(probe.get("ok") and probe["latency_ms"] > timeout * 1000) or
                                           ("timed out" in (probe.get("error") or ""))),
    )


def check_hypothesis(h, dg: dict) -> str | None:
    """Return a reason if the hypothesis contradicts the digest, else None. Deterministic, conservative."""
    if h.category == "bad_deploy":
        if not dg["checkout_deploys_in_window"]:
            return "bad_deploy claims a checkout release caused this, but no checkout deploy happened in the incident window"
    elif h.category == "dependency_contract_change":
        if not dg["contract"]["missing_keys"]:
            return "contract change claimed, but every key checkout reads is present in the dependency response"
    elif h.category == "dependency_latency":
        if not dg["latency"]["probe_exceeds_timeout"]:
            return "latency claimed, but the dependency probe answered within checkout's timeout"
    return None
