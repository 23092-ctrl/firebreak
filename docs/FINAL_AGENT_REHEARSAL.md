# Historical default-agent rehearsal (pre-competitive iteration)

> **Status:** preserved historical evidence from before the competitive hardening, model-generated repository workflow, and final clean rehearsal. The current final default-agent rehearsal is `results/final_competitive_rehearsal/rehearsal.json`; do not present this earlier run as the final current-tree rehearsal.

- **Date:** 2026-12-25 (run started 01:12:55 UTC, finished 01:25:24 UTC)
- **Code:** `HEAD` `adb64ef` + working-tree changes; exact config in `results/final_agent_rehearsal/config.json`
- **Result:** **7/7 incidents RESOLVED, all 7 live-recovery checks passed, all 7 incident hash chains verified**
- **Mode:** clean console start with default agent, default local model, default ports, no environment override other than `PYTHONPATH=.` and `PYTHONUNBUFFERED=1`

This is the final controlled rehearsal of the current default submission path (`python -m firebreak.server` → `llm` agent → local Ollama). It is separate from the historical 45-incident Run 4 benchmark and does not modify any benchmark rows.

## 1. Configuration captured before the run

`results/final_agent_rehearsal/config.json` records:

| Field | Value |
|---|---|
| Git HEAD / branch | `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` / `main` |
| Worktree diff hash | `6aba948549699114e97363f88b262f3e29c4b72b7b91e3b78e1e349b698d085d` |
| Agent implementation | `firebreak/open_agent.py::OpenModelAgent`; no external tool loop |
| Provider / model | Ollama `/api/chat`, `qwen2.5:3b` |
| Model digest / size | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` / 1,929,912,432 bytes (3.1B, Q4_K_M) |
| Ollama | `0.40.21`, `http://127.0.0.1:11434` |
| Python / platform | 3.12.16 / Linux 7.3.7-arch1-1 x86_64 |
| Docker / runtime image | Server 29.10.1 / `python:3.14-slim` ID `sha256:0514bc76712d64f8bb48adcb95b1ab0d88c69fee95d62fe4c18ee948bee9b1e1` |
| Generation | JSON-schema format, temperature 0, seed 0, `num_ctx=4096`, `num_predict=700`, `keep_alive=30m`, non-streaming, HTTP timeout 150 s |
| Retry/fallback | No provider HTTP retries; 2 diagnosis evidence rounds; at most 3 proposal attempts; RuleAgent fallback only on provider failure/invalid output; approval wait 600 s |
| Prompt version / hash | `post-Run4-schema-drift-backcompat-v1` / `1167268bcee07a27e004d28b1619ef287b91908fc8574745eacbaebe8c53ee10` |
| Policy | `2026-12-23.1`, hash `13649b45bc47` |
| `open_agent.py` hash | `e18136e96d48bf5b5c81b1a38d4b482a15f941dfc3360ae6deacf471c0d822ef` |
| `store.py` hash | `dd3d3fd1e80366a4c2286ade8651b3543afe8e453d0fa4e8dade90da2abe6593` |
| `server.py` hash | `ad6d3135d1607f19607895d2dd80446c00817e7f8afc25f75037e4889e7e480e` |

The three source hashes computed after the run still match the config. Only documentation was written while the run was in progress. The model is under the **Qwen Research License (non-commercial)**; see `THIRD_PARTY.md`.

Console startup in this run was **7.11 s**. Initial verified defaults were `agent=llm`, checkout `v1` with `INV_TIMEOUT=1.0`, inventory `v1`, no active incident, no pending approval.

## 2. Incidents

The driver ran a deterministic sequence: `bad_deploy` ×3, `slow_dependency` ×2, `schema_drift` ×2. Between incidents it reset to the healthy baseline and waited 2 s. For code patches only, it asserted `AWAITING_APPROVAL` with shadow passed, waited 1.5 s, then approved through `/api/incidents/{id}/approve` as an operator.

`wall` is from the chaos request until terminal state (includes fault deployment/breach wait and the 12 s recovery confirmation window). `exec` is from the incident's first state event until terminal state.

| Scenario | Incident | Result | Proposed change (action hash) | Operator approval | wall / exec (s) |
|---|---|---|---|---|---|
| `bad_deploy` #1 | `INC-20261225-011315-96a5` | RESOLVED | rollback checkout to `v1` (`6d6bdf742409`) | not required | 86.39 / 82.17 |
| `bad_deploy` #2 | `INC-20261225-011450-e811` | RESOLVED | rollback checkout to `v1` (`6d6bdf742409`) | not required | 86.42 / 81.84 |
| `bad_deploy` #3 | `INC-20261225-011626-6440` | RESOLVED | rollback checkout to `v1` (`6d6bdf742409`) | not required | 87.12 / 82.43 |
| `slow_dependency` #1 | `INC-20261225-011800-1fde` | RESOLVED | set `INV_TIMEOUT=0.1`, `FALLBACK=accept_pending` (`736e491179d6`) | not required | 90.06 / 87.97 |
| `slow_dependency` #2 | `INC-20261225-011939-e28f` | RESOLVED | set `INV_TIMEOUT=0.1`, `FALLBACK=accept_pending` (`736e491179d6`) | not required | 85.44 / 82.97 |
| `schema_drift` #1 | `INC-20261225-012114-f1b5` | RESOLVED | checkout `app.py` line 38 code patch (`1910450d34c0`) | approved by `console-operator` after shadow pass | 130.99 / 128.34 |
| `schema_drift` #2 | `INC-20261225-012334-6710` | RESOLVED | checkout `app.py` line 38 code patch (`1910450d34c0`) | approved by `console-operator` after shadow pass | 103.68 / 100.68 |

All incidents used `llm:qwen2.5:3b`; `fallback_used` was false for all 7. The operator made exactly one approval per code-patch incident (2 total). No naive/automatic deployment path ran.

### Control-chain evidence

- **Evidence-checked diagnosis:** The model returned multiple hypotheses; the deterministic checker rejected unsupported alternatives. In schema-drift #1 it rejected `bad_deploy` (“no checkout deploy happened in the incident window”) and `dependency_latency` (“probe answered within checkout's timeout”), leaving `dependency_contract_change`. In schema-drift #2 it rejected the latency claim. Similar rejection of unsupported alternatives occurred in the other incidents. Thus accepted diagnoses were correct for all 7, while the raw model diagnosis was not correct by itself in every incident.
- **Shadow replay:** Every shadow verdict passed. `bad_deploy` and `slow_dependency` passed `V1_failing_requests_recovered`, `V2_no_regression`, `V3_latency_slo`, `V4_no_new_error_classes`, and `V5_data_integrity`. Both schema-drift patches additionally passed `V6_backward_compatible` against the prior inventory response. This confirms the pre-rehearsal server fix: both schema incidents now include a v2 inventory deploy in the evidence window and V6 in the shadow proof.
- **Policy gate:** Non-code actions received `PROMOTE` with ownership/proof/attempt-budget checks passing. Both code patches received `AWAIT_APPROVAL` with `P1_ownership`, `P2_patch_size`, `P3_patch_content`, `P5_shadow_proof`, and `P6_attempt_budget` passing and `P7_human_approval=PENDING`; after the explicit operator approval, the gate returned `PROMOTE` with `P7=PASS`.
- **Schema patch content:** The model generated the same one-line change both times:
  `available = stock['quantity'] if 'quantity' in stock else stock['qty'] if 'quantity' in stock or 'qty' in stock else stock['sku']`
  It was not hand-edited. The redundant condition is model output and harmless for this scenario; V6 tested it with the old `qty` response and V1–V5 tested it with the new `quantity` response.
- **Recovery confirmation:** `verify.ok` was true for all incidents and final production was healthy. Live recovery observations: `bad_deploy` statuses all 200 at p95 16.3/11.3/11.9 ms; `slow_dependency` statuses all 202 at p95 110.6/111.0 ms (fallback accepts pending stock); `schema_drift` statuses all 200 at p95 16.4/12.7 ms.
- **Audit chain:** `firebreak.store.verify_chain` passed for all 7 incidents in the archived `incidents.db` (134 events total); each DB state matched the recorded state. Per-incident raw events are in `results/final_agent_rehearsal/<scenario>-<n>-events.json`; the full driver summary is `rehearsal.json`.
- **Cleanup:** After the run, no `firebreak.server` process, no container or network labeled `firebreak=1` remained, and only Ollama was listening on a relevant localhost port. The final console state was the healthy baseline with no active/pending incident.

### Separate default-LLM browser/UI smoke

After the archived 7-incident run, a separate headless Chromium smoke drove the actual console at
`http://127.0.0.1:8080` with the default `llm` agent. It is not included in the archived 7-incident count.

- Initial UI: Healthy, agent `llm`, checkout `v1` (`INV_TIMEOUT=1.0`), inventory `v1`.
- Clicking “Ship a bad checkout release” produced incident `INC-20261225-014036-d2ac`, which reached `RESOLVED` through
  a rollback proposal, passing shadow replay (`PASS`), and a `PROMOTE` gate decision. The detail API verified 18 events
  and `verify.ok=true`; the UI showed the current incident, `Record intact`, `Replay passed`, `Allowed`, and recovery.
  (The captured DOM's event count can lag one 1.5 s poll behind the incident API; the API record verifies all 18 events.)
- Reset returned the console to the healthy baseline. Console errors, page errors, and failed requests were all empty
  in the clean run.
- The first UI attempt showed only failed external Google Font requests (product behavior was correct). The external
  font links were removed from `web/index.html`, so the console now makes no external requests; `THIRD_PARTY.md` was
  updated accordingly and the clean rerun passed.
- Raw UI smoke artifacts: `results/final_agent_rehearsal/browser_smoke.json` and `browser_smoke_incident.json`.
  Target server tests were rerun after the static HTML change: `4 passed in 80.92s`; non-Docker tests also passed.

## 3. Resource observations

Resources were sampled about every 4 s during the run into `resources.jsonl` (121 samples; 112 included active Firebreak container stats). The measurements are from a **shared 7.52 GiB host**, not a clean benchmark machine:

- Minimum `MemAvailable`: **0.50 GiB** at 01:14:21 UTC; maximum observed available: 1.04 GiB. This host had unrelated Greenbone security containers running throughout; they were not stopped or altered.
- Ollama `qwen2.5:3b` was loaded in all 121 samples at **2.2 GB** and reported **100% CPU**, context 4096, runner `llamacpp`.
- Configured limits: **96 MiB and 1 CPU per service container**. Sampled Firebreak container counts reached 5 concurrent containers; the schema compatibility replay can temporarily require up to 6 (production 2 + main shadow 2 + compatibility shadow 2). Observed container memory reached about 57.5 MiB for production checkout and 26.6 MiB for production inventory; shadow containers were in the same range.
- **Implication:** the default 3B model on CPU is the dominant latency and headroom cost. A local demo should use a reasonably idle machine with at least 8 GiB RAM and preferably more, close other heavy applications, and not run concurrent Docker workloads. The times in this rehearsal include that host pressure and are not directly comparable to Run 4's benchmark host.

## 4. Failures found during this rehearsal phase and fixes

Two real control-plane defects were found before this final run. Both are fixed in the current worktree and covered by focused tests:

1. **Concurrent SQLite reads/writes (`attempt 1`).** After the first 4 incidents resolved, `GET /api/state` failed with `sqlite3.InterfaceError: bad parameter or other API misuse` and a resulting invalid transition during `slow_dependency` #2. Cause: the same SQLite connection was read while the worker appended events. Fix in `firebreak/store.py`: serialize `state`, initial `step` lookup, `events`, and `incidents` with the store lock; the external step callback still runs outside the lock. Regression: `tests/test_store.py` runs 8 readers and 4 writers × 600 writes then verifies the chain. Raw failed attempt preserved at `results/final_agent_rehearsal_attempt1_concurrency_failure/`.
2. **Fault injection vs autopilot start (`attempt 2`).** Schema-drift #2 completed as RESOLVED, but its evidence window lacked the inventory v2 deploy, so V6 was absent from shadow proof. Cause: autopilot started the incident worker while `bench.inject()` was still deploying the v2 container but before the production state was saved. Fix in `firebreak/server.py`: `inject_lock`/`injecting` state guards reset, chaos, respond, and autopilot; chaos rejects an already-active worker and respond rejects injection in progress. Regression: `tests/test_server.py::test_autopilot_waits_for_fault_injection_to_finish` delays `_save`, waits through the delay, and verifies no incident starts before injection completes, then verifies the digest contains inventory v2 and the chain. Raw pre-fix attempt preserved at `results/final_agent_rehearsal_attempt2_schema_race/`.

The two failed rehearsal attempts are retained as evidence and are **not** counted in this run's 7/7 result. Prior default-agent smoke evidence in `results/development_smoke/` also remains unchanged; it documents stochastic schema-drift behavior (RESOLVED on one repeat, safe ESCALATED on another).

## 5. Scope and reproducibility

- Raw summary: `results/final_agent_rehearsal/rehearsal.json`
- Per-incident events: `results/final_agent_rehearsal/*-events.json`
- Logs: `driver.log`, `server.log`
- Archived database: `incidents.db`
- Resource samples: `resources.jsonl`
- Config: `config.json`

This rehearsal demonstrates the current local default path on seven incidents. It is not a statistical benchmark and does not replace the separately preserved 45-incident Run 4 benchmark. The local model remains stochastic; safe escalation remains a valid outcome when a candidate fails verification. See `docs/COMPETITION_READINESS_REPORT.md` for final verification status and disclosed limitations.
