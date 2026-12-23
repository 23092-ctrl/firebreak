# Firebreak

**Let AI agents fix production incidents, without trusting them.**

Firebreak is an autonomous incident responder. When a service starts failing, its agents investigate and propose a fix.
The fix never goes straight to production. It is first replayed against the *real failing requests* in a throwaway
copy of production, checked against a deterministic policy gate, and only then promoted. Afterwards, recovery is
confirmed from live traffic. Every step lands in a tamper-evident incident record.

```
production ──► incident detected ──► agents: facts → diagnosis (evidence-checked) → typed fix proposal
                                                                      │
                     shadow sandbox: replay failing + working traffic, check 6 invariants
                                                                      │
                     policy gate: ownership, patch rules, proof bound to the exact fix, human approval for code
                                                                      │
                               promote ──► confirm recovery on live traffic ──► resolved / retry / escalate
```

## What is in the box

- A small containerised shop (checkout + an inventory service owned by "another team") with a chaos panel for three
  realistic failures: a bad checkout release, the inventory API renaming a field, and a slow inventory dependency.
- An incident engine with a persistent state machine and hash-chained event log (`firebreak/engine.py`, `store.py`).
- A shadow verifier that replays captured traffic in an ephemeral sandbox with a database snapshot and checks:
  failing requests recovered, no regression, latency objective, no new error classes, data integrity, and that the fix
  still works with the dependency's *previous* release (`shadow.py`).
- A deterministic policy gate that no model can override (`policy.py`).
- Agents: a rule-based baseline, an agent on a **free local model** (Ollama, default `qwen2.5:3b`; any OpenAI-compatible
  endpoint also works) and an optional Claude adapter. Agents can only read through tools and propose typed actions.
- A web console (`web/`, `firebreak/server.py`) and a benchmark harness (`firebreak/bench.py`, `analyze.py`, `latent.py`).

## Run it

Requirements: Linux or macOS with Docker, Python 3.12, and (for the model-driven agent) [Ollama](https://ollama.com)
with `ollama pull qwen2.5:3b`.

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e . pytest httpx
docker pull python:3.14-slim
.venv/bin/python -m firebreak.server          # open http://127.0.0.1:8080, break something, watch it respond
FIREBREAK_AGENT=rules .venv/bin/python -m firebreak.server   # no model needed
.venv/bin/python -m pytest -q                 # unit + Docker integration tests
.venv/bin/python -m firebreak.bench --seeds 5 --out results/bench.jsonl && .venv/bin/python -m firebreak.analyze results/bench.jsonl
```

## Results

See [`docs/BENCHMARK.md`](docs/BENCHMARK.md). Every number there is produced by the scripts above from the raw files in
`results/`, including the runs where Firebreak failed.

## Honest limits

Two small services; HTTP replay only; the sandbox mirrors the dependency rather than recording it; recovery is judged
over a short window; the free 3B model is weak, and the deterministic checks carry much of the load. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Third-party components and licenses: [`THIRD_PARTY.md`](THIRD_PARTY.md).
