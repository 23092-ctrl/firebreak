# Benchmark run 1

- Code measured: commit a6b538c (agent before diagnosis-constrained action kinds).
- 45 incidents: 3 faults x 3 arms x seeds 100-104. Machine: i5-1135G7 CPU, 8 GB RAM; heavy swapping during part of the run
  (other applications were open until ~20:10 UTC), which inflates times.
- Files: bench.jsonl (one row per incident, raw), bench_incidents/*.db (full hash-chained incident logs),
  bench_analysis.md (firebreak.analyze output), bench_latent.jsonl (firebreak.latent, baseline-relative version).
- An earlier attempt was aborted after 2 incidents by a configuration bug: ../bench_aborted_basebug.*.
