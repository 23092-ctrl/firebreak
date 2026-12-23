# Devpost submission draft (numbers filled only from analyze.py output)

## Tagline
Let AI agents fix production, without trusting them.

## Inspiration
Teams are not afraid that agents are dumb; they are afraid that agents are confidently wrong in production. Every
on-call engineer has seen a "fix" that cleared the alert and broke something else. We wanted an agent that has to
*prove* a fix against the traffic that actually failed before it is allowed anywhere near customers.

## What it does
- Watches a live service, opens an incident on its own when the error budget is breached.
- Agents gather deterministic facts (error clusters, deploy history, dependency contract and latency probes), diagnose,
  and propose one typed change: rollback, configuration change, restart, or a one-line code patch.
- A deterministic evidence check throws out diagnoses that contradict the facts.
- Each proposal is replayed in a throwaway copy of production against the captured failing requests and recent
  working requests, then checked against six invariants, including "still works with the dependency's previous release".
- A policy gate that no model can override enforces ownership (it never touches another team's service), patch rules,
  proof bound to the exact candidate, and human approval for code.
- Promotion, then recovery confirmed from live traffic. Failed attempts feed their evidence back to the agent.
- Every step is written to a hash-chained incident record that anyone can verify.

## How we built it
Python control plane, Docker for production and sandbox environments, SQLite for state and the event chain, FastAPI and a
plain JavaScript console. The agent runs on a free local model (Qwen2.5-3B via Ollama on a laptop CPU); the same
interface accepts any OpenAI-compatible endpoint or Claude.

## Results
<!-- paste the table from: .venv/bin/python -m firebreak.analyze results/bench.jsonl -->
<!-- paste latent-defect summary from: .venv/bin/python -m firebreak.latent results/bench.jsonl -->

## Challenges
- A 3B model on CPU is weak: 0/4 correct diagnoses and 0/4 applicable patches in our first probe. Designing the
  agent-computer interface (deterministic digest, line-numbered patches, diagnosis-constrained action menu, evidence
  feedback) mattered more than prompting.
- Our own verifier had gaps we only found by testing it against the model: a patch passed replay but would have crashed
  against the previous dependency release, which led to the backward-compatibility invariant.

## What's next
Recorded-response sandboxes for third-party dependencies, longer canary windows, multi-line patches with tests,
integrations with real alerting and CI.

## Built with
python, docker, sqlite, fastapi, ollama, qwen2.5, javascript
