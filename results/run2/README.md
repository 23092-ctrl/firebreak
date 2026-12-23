# Benchmark run 2

- Code measured: commit 92b78d2 (diagnosis-constrained action kinds; sandbox feedback carries evidence).
- 45 incidents: 3 faults x 3 arms x seeds 100-104, same design as run 1. Memory was not under pressure during this run.
- Caveat: all 5 naive-arm slow_dependency resolutions came from the agent's rule-based fallback, after the model proposed a
  code patch that the agent itself refused as unjustified ("model step fell back to rules" column). They are not model fixes.
- Firebreak slow_dependency: the model chose the right kind of fix (configuration) but proposed INV_TIMEOUT=2.0 repeatedly;
  every attempt was rejected by the latency invariant (15 sandbox rejections) and the incidents escalated.
- Files: bench.jsonl, bench_incidents/*.db, bench_analysis.md, bench_latent.jsonl (0 latent defects in both arms).
