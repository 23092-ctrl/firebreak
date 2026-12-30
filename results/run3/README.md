# Benchmark run 3

- Code measured: commit cabf7be (repeat-proposal guard; latency fact fed to the agent).
- 45 incidents: 3 faults x 3 arms x seeds 100-104, same design as run 1.
- Caveat: commit 69de7b2 (fact-derived discrete timeout options) landed while this run was in progress (22:09 UTC);
  the benchmark process had already imported cabf7be, so its results do not include that fix.
- Firebreak slow_dependency: still 0/5 (all escalated). The model chose configuration and proposed INV_TIMEOUT=2.0;
  the sandbox rejected it for latency (p95 above the 300 ms SLO), then the repeat-proposal guard refused the same
  proposal twice without another sandbox run (1 sandbox rejection per incident instead of 3 in run 2).
- Firebreak schema_drift: the model's first raw diagnosis was still wrong (bad_deploy), but the deterministic evidence
  check rejected it and remediation acted on dependency_contract_change in 5/5 incidents.
- Caveat: all 3 naive-arm slow_dependency resolutions came from the agent's rule-based fallback after the model proposed
  a code patch that the agent refused as unjustified ("model step fell back to rules" column). They are not model fixes.
- Files: bench.jsonl, bench_incidents/*.db, bench_analysis.md, bench_latent.jsonl (0 latent defects: naive 0/8, firebreak 0/5).
- Git provenance (audited 2026-12-24): commits 69de7b2 and adb64ef captured partial output while this run was active.
  HEAD contains only 9 rows (seed 100), 9 log lines, and 7 incident DBs, including a mid-incident snapshot of
  `rules-bad_deploy-101.db`. The completed 45-row files and all 30 non-naive incident DBs are in this working tree and
  were not previously committed. The first 9 rows are unchanged; the completed files only append seeds 101-104.
  `naive` rows have no DB by design (the naive arm uses an in-memory store). All 30 committed/untracked DBs here and
  all 30 in Run 4 verify against their JSON row heads and final states. See `docs/FINAL_RELEASE_AUDIT.md`.
