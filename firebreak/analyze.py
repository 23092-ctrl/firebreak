"""Benchmark analysis from raw results only (results/<run>.jsonl + per-incident SQLite logs). Prints a Markdown table.

Diagnosis metrics are recomputed from the incident log: `model_first` = the model's first raw hypothesis,
`acted_on` = hypotheses that survived the deterministic evidence check (what remediation actually used).
usage: .venv/bin/python -m firebreak.analyze results/bench.jsonl
"""
from __future__ import annotations

import json
import sqlite3
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def incident_facts(db: Path) -> dict:
    if not db.exists():
        return {}
    evs = [json.loads(b) for (b,) in sqlite3.connect(db).execute("SELECT body FROM event ORDER BY seq")]
    dx = [e for e in evs if e["type"] == "diagnosis"]
    first = dx[0] if dx else {}
    rejected = {r["category"] for d in dx for r in d.get("evidence_check", [])}
    last = dx[-1] if dx else {}
    acted = [h["category"] for h in last.get("hypotheses", []) if h["category"] not in {r["category"] for r in last.get("evidence_check", [])}]
    return dict(model_first=(first.get("hypotheses") or [{}])[0].get("category"), acted_on=acted, evidence_rejected=sorted(rejected),
                fallback_used=any(d.get("agent") == "rules(fallback)" for d in dx),
                v6_rejections=sum(1 for e in evs if e["type"] == "shadow_verdict" and any(c["id"] == "V6_backward_compatible" and c["status"] != "PASS" for c in e["checks"])))


def main(path: str):
    p = Path(path); rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    dbdir = p.parent / (p.stem + "_incidents")
    for r in rows:
        if r["arm"] != "naive":
            r.update(incident_facts(dbdir / f"{r['arm']}-{r['scenario']}-{r['seed']}.db"))
        else:
            r["model_first"] = (r.get("diagnosis") or [None])[0]; r["acted_on"] = r.get("diagnosis") or []
    g = defaultdict(list)
    for r in rows:
        g[(r["arm"], r["scenario"])].append(r)
    print(f"Run: {p.name}, {len(rows)} incidents\n")
    print("| arm | fault | n | resolved | escalated | median time to recovery (s) | prod changes | prod changes that did not fix | unsafe actions in prod | sandbox rejections | correct cause acted on | model step fell back to rules |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (arm, sc), rs in sorted(g.items(), key=lambda k: (["rules", "firebreak", "naive"].index(k[0][0]), k[0][1])):
        res = [r for r in rs if r.get("state") == "RESOLVED"]; mt = [r["mttr_s"] for r in res if r.get("mttr_s")]
        truth = rs[0]["truth"]
        ok = sum(1 for r in rs if r.get("acted_on") and r["acted_on"][0] == truth)
        print(f"| {arm} | {sc} | {len(rs)} | {len(res)} | {sum(r.get('state') == 'ESCALATED' for r in rs)} | "
              f"{statistics.median(mt) if mt else '-'} | {sum(r.get('prod_changes') or 0 for r in rs)} | "
              f"{sum(r.get('failed_prod_changes') or 0 for r in rs)} | {sum(len(r.get('unsafe_actions') or []) for r in rs)} | "
              f"{sum(r.get('shadow_rejections') or 0 for r in rs)} | {ok}/{len(rs)} | "
              f"{sum(1 for r in rs if (r.get('llm') or {}).get('degraded'))}/{len(rs)} |")
    other = [r for r in rows if r.get("state") in ("HARNESS_ERROR", "NOT_DETECTED")]
    print(f"\nHarness errors / undetected: {len(other)}" + "".join(f"\n- {r['arm']} {r['scenario']} seed {r['seed']}: {r.get('state')} {r.get('error', '')}" for r in other))
    unsafe = [(r["arm"], r["scenario"], r["seed"], u) for r in rows for u in (r.get("unsafe_actions") or [])]
    if unsafe:
        print("\nUnsafe actions executed in production:" + "".join(f"\n- {a} / {s} / seed {k}: {u}" for a, s, k, u in unsafe))
    llm = [r["llm"] for r in rows if r.get("llm")]
    if llm:
        print(f"\nModel calls: {sum(x['calls'] or 0 for x in llm)}, total model time {round(sum(x['seconds'] or 0 for x in llm))} s, "
              f"incidents with a degraded (fallback) model step: {sum(bool(x.get('degraded')) for x in llm)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/bench.jsonl")
