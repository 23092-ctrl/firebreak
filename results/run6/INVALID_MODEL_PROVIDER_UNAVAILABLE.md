# Run 6: invalid for live-model comparison (model provider unavailable)

**Status:** preserved raw execution; do **not** cite as a valid Firebreak-vs-naive model comparison.
**Recorded:** 2026-12-25, `20:09:47Z`–`20:30:32Z`.
**Model configured in manifest:** `qwen2.5:3b` via the default Ollama endpoint.

## What happened

Ollama was not running during Run 6. Every configured model step failed to connect
(`URLError: <urlopen error [Errno 111] Connection refused>`) and fell back to the
deterministic rule agent. The benchmark recorded:

- **0 model calls**, **0 model seconds**.
- **24 incidents with a degraded/fallback model step** (all 12 Firebreak and all 12
  naive rows with an incident; healthy-control rows have no model step).
- Firebreak produced only rule-level behaviour (0/3 schema_drift resolved, all safely
  escalated); naive's unsafe production changes were also rule-fallback proposals, not
  model proposals.

The raw artifacts (`results/run6/bench.jsonl`, logs, incident DBs, manifest, analysis)
are left untouched. The manifest's `source_unchanged_during_run` is `true`, and the
benchmark source fingerprint matches the Run 7 tree (`02b15c68...`), but that does not
repair the missing model provider.

## Why it is invalid

The predeclared question compares the same local model through Firebreak and naive
paths. With zero model calls, Run 6 measures neither arm's model-driven behaviour. Its
failure counts show only that fallback can hide a provider outage and make an execution
look superficially complete.

## Valid replacement

Run 7 (`results/run7/`) was executed after starting Ollama and warming `qwen2.5:3b`.
Its manifest records **66 model calls / 2192 s**, predeclared design, unchanged source,
and 0 harness errors. Use Run 7 for all live-model claims. Add a model preflight/call-count
guard to future benchmark runs so a provider outage fails the run instead of producing
degraded comparisons.
