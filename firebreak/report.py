"""Assemble docs/BENCHMARK.md from raw result files only (method doc + each run's README, analysis and latent check)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    out = [(ROOT / "docs" / "BENCHMARK_METHOD.md").read_text(), "\n# Results\n",
           "Every table below is the verbatim output of `firebreak.analyze` on the raw result files in `results/`. "
           "Runs measured different code versions and are never merged.\n"]
    for run in sorted((ROOT / "results").glob("run*")):
        if not (run / "bench_analysis.md").exists():
            continue
        out.append(f"\n## {run.name}\n")
        if (run / "README.md").exists():
            out.append("\n".join(l for l in (run / "README.md").read_text().splitlines() if not l.startswith("# ")) + "\n")
        out.append((run / "bench_analysis.md").read_text())
        lat = run / "bench_latent.jsonl"
        if lat.exists():
            rows = [json.loads(l) for l in lat.read_text().splitlines() if l.strip()]
            by = {}
            for r in rows:
                by.setdefault(r["arm"], []).append(r["latent_defect"])
            out.append("\nLatent defects (baseline-relative, `firebreak.latent`): " +
                       ", ".join(f"{a}: {sum(v)}/{len(v)} patched resolutions" for a, v in sorted(by.items())) + "\n")
    (ROOT / "docs" / "BENCHMARK.md").write_text("\n".join(out))
    print("wrote docs/BENCHMARK.md")


if __name__ == "__main__":
    main()
