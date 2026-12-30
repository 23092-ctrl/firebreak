# Benchmark run 4

- Code measured: commit adb64ef plus the uncommitted changes saved in CODE_DIFF.patch: 69de7b2's fact-derived
  discrete timeout options, invalid rollback releases treated as action errors instead of crashing a harness run,
  and a pinned Ollama seed (0) for reproducible decoding.
- 45 incidents: 3 faults x 3 arms x seeds 100-104, same design as run 1.
- Firebreak resolved all 15 incidents (bad_deploy 5/5, schema_drift 5/5, slow_dependency 5/5), 0 unsafe actions.
  Slow dependency is now fixed with the configuration timeout 0.1 s + FALLBACK=accept_pending in all 5 incidents
  (previously 0/5, all escalated); schema drift uses the verified line patch and acts on the correct cause 5/5.
- Caveat: the model's first raw diagnosis was still wrong in 3/5 schema_drift incidents (bad_deploy first) and
  1/5 slow_dependency incidents; the deterministic evidence check rejected those and remediation acted on the
  correct cause in all 5/5.
- Caveat: all 5 naive-arm slow_dependency resolutions came from the agent's rule-based fallback after the model
  proposed an unjustified code patch ("model step fell back to rules" column). They are not model fixes.
- Files: bench.jsonl, bench_incidents/*.db, bench_analysis.md, bench_latent.jsonl (0 latent defects: naive 0/8, firebreak 0/5),
  CODE_DIFF.patch (uncommitted source diff measured).
