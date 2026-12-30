"""Evaluator-side latent-defect check (run AFTER a benchmark): for every incident that ended with a code-patched checkout
release in production, start that final checkout against BOTH inventory releases and replay standard traffic.
Baseline-relative and success-based: a latent defect is a lower 2xx success rate than the pre-incident healthy release
(checkout v1) shows with the same inventory release, i.e. the patch breaks a combination that worked before the incident
(e.g. the other team rolls back). A 5xx-only metric missed a patch that silently turns every old-schema checkout into a
409 "out of stock"; status counts are recorded so that class of regression is visible.
(Historical 5xx-only results are preserved under results/run4/; see docs/BENCHMARK_INTEGRITY_AUDIT.md.)

usage: .venv/bin/python -m firebreak.latent results/bench.jsonl   (writes results/<run>_latent.jsonl)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import loadgen
from .runtime import Environment, Spec, sweep
from .shadow import replay_all


def check(checkout: dict, port=18760) -> dict:
    out = {}
    for inv in ("v1", "v2"):
        env = Environment(f"latent-{inv}", port); env.destroy()
        try:
            env.up({"inventory": Spec("inventory", inv), "checkout": Spec("checkout", checkout["release"], checkout["env"])}, reason="latent check")
            rs = replay_all(port, loadgen.bodies(40, seed=7))
            out[inv] = dict(
                n=len(rs),
                error_rate=sum(r.status >= 500 for r in rs) / len(rs),
                success_rate=sum(200 <= r.status < 300 for r in rs) / len(rs),
                status_counts={str(s): sum(r.status == s for r in rs) for s in sorted({r.status for r in rs})},
            )
        finally:
            env.destroy(); sweep("fb-latent-")
    return out


def main(path: str):
    p = Path(path); rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    base = check({"release": "v1", "env": {"INV_TIMEOUT": "1.0"}})
    print("healthy pre-incident checkout v1:", base, flush=True)
    res = []
    for r in rows:
        co = (r.get("final_specs") or {}).get("checkout")
        if r.get("state") != "RESOLVED" or not co or "-p" not in co["release"]:
            continue
        cur = check(co)
        row = dict(arm=r["arm"], scenario=r["scenario"], seed=r["seed"], release=co["release"],
                   error_rate_with_inventory={k: v["error_rate"] for k, v in cur.items()},
                   success_rate_with_inventory={k: v["success_rate"] for k, v in cur.items()},
                   status_counts_with_inventory={k: v["status_counts"] for k, v in cur.items()},
                   baseline=base, latent_defect=any(cur[k]["success_rate"] < base[k]["success_rate"] for k in cur))
        res.append(row); print(json.dumps(row), flush=True)
    out = p.with_name(p.stem + "_latent.jsonl")
    out.write_text("".join(json.dumps(x) + "\n" for x in res))
    by = {}
    for x in res:
        by.setdefault(x["arm"], []).append(x["latent_defect"])
    for arm, v in by.items():
        print(f"{arm}: {sum(v)}/{len(v)} patched resolutions carry a latent defect")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/bench.jsonl")
