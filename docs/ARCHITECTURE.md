# Firebreak architecture

Firebreak lets AI agents fix production incidents without trusting them. An agent may only *propose* a typed change;
the change reaches production only after it (1) survives a replay of the real failing traffic in a throwaway copy of
production and (2) passes a deterministic policy gate. Every step is recorded in a hash-chained incident log.

```
 customers ──► checkout (ours) ──► inventory (other team)        production, Docker network fb-demo-prod
                 │ request/response capture, error log, metrics
                 ▼
   telemetry: SLO detection, error clustering, deploy history ──► incident opened (autopilot)
                 │
        ┌────────┴────────────────────────── agents (read-only tools, typed JSON out) ──────────────┐
        │ digest: contract / latency / deploy correlation  →  diagnosis  →  evidence check (det.)   │
        │ remediation: action choice → focused one-line patch (when a patch is chosen)               │
        └────────┬───────────────────────────────────────────────────────────────────────────────────┘
                 ▼ proposal (rollback | set_config | restart | code_patch)
   shadow sandbox: new network + SQLite snapshot + mirrored dependency condition
       replay failing + recent working requests → V1 recovered · V2 no regression · V3 latency SLO
       V4 no new error classes · V5 data integrity · V6 still works with the dependency's previous release
                 ▼ verdict bound to the candidate's hash
   policy gate (no LLM input): ownership · patch size/content · proof matches exact candidate · attempt budget
       · human approval for code patches (bound to action + candidate hash)
                 ▼ PROMOTE
   deploy → recovery verifier (live post-promotion traffic only) → RESOLVED, or back to remediation, or ESCALATED
```

## Components (`firebreak/`)

| Module | Responsibility | Deterministic? |
|---|---|---|
| `runtime.py` | prod and sandbox environments on Docker, releases, deploy history, DB snapshot | yes |
| `telemetry.py` | SLO state, incident start, error clusters, deploy history | yes |
| `digest.py` | incident facts for agents and the diagnosis evidence check | yes |
| `agents.py` | read-only tool surface, `RuleAgent` (fallback and benchmark baseline) | yes |
| `open_agent.py` | agent on a free/local model (Ollama, or any OpenAI-compatible endpoint) | no (model) |
| `llm_agent.py` | optional Claude agent: tool loop + schema-constrained answers | no (model) |
| `actions.py` | the only actions that exist; allowlists, exact or line-based patches | yes |
| `shadow.py` | sandbox replay and invariants V0–V6 | yes |
| `policy.py` | gate P1–P7, policy version and hash | yes |
| `engine.py` | incident state machine, retries with verdict feedback, promotion, recovery check | yes |
| `store.py` | SQLite incident store, transactional hash-chained events, chain verification | yes |
| `server.py`, `web/` | console API and UI | yes |
| `bench.py` | benchmark harness (rules / firebreak / naive arms), raw JSONL | yes |

## Safety properties and where they are tested

| Property | Test |
|---|---|
| Wrong fixes are rejected by replay (restart of a bad release, timeout raise for schema drift, timeout raise for a slow dependency on latency) | `tests/test_shadow_integration.py` |
| A fix that only works with the new dependency API is rejected (V6) | `test_backward_compatibility_catches_fix_that_only_works_with_new_dependency` |
| Agents cannot change another team's service, even with a passing replay | `test_other_teams_service_blocked_even_with_passing_shadow`, e2e schema-drift test |
| Proof and approval are bound to the exact candidate | `test_shadow_proof_must_match_exact_candidate`, `test_patch_needs_bound_human_approval` |
| Forbidden code in patches is refused, including line-based patches | `test_forbidden_patch_content`, `test_line_edits_are_resolved_and_scanned_by_the_gate` |
| Model failures (refusal, truncation, malformed JSON, outage) fall back to rules | `tests/test_llm_agent.py` |
| Full autonomous loop on real containers | `tests/test_engine_e2e.py`, `tests/test_server.py` |

## Known limits

- The demo system is two small services; replay covers HTTP requests to checkout, not background jobs or queues.
- The sandbox mirrors the dependency by running its release with the same runtime condition; against a real third-party
  dependency it would need recorded responses instead.
- Recovery is judged on live traffic for ~12 s after promotion; slow-burning regressions would need longer windows.
- The code-patch path is single-line by design, and patches always require approval.
- The local 3B model is weak at diagnosis; the deterministic evidence check and rule fallback carry much of that load.
  The benchmark reports this rather than hiding it.
