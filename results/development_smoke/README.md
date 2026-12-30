# Actual-agent integration smoke (default Ollama path)

- **Date:** 2026-12-24
- **Code:** worktree at `HEAD` `adb64ef` plus the post-Run-4 changes, including the schema-drift prompt clarification in `firebreak/open_agent.py`.
- **Configuration:** default `python -m firebreak.server` with no `FIREBREAK_AGENT` override (`agent=llm`), local Ollama `qwen2.5:3b`, Docker production/sandbox environments.
- **Scope:** verification evidence only. Not merged into Run 3 or Run 4 benchmark results; no benchmark rows were modified.

## Results

| Attempt | Bad deploy | Slow dependency | Schema drift | Outcome / qualification |
|---|---|---|---|---|
| 1 — before prompt clarification (`attempt1_before_prompt_fix/`) | RESOLVED, 84.6 s | RESOLVED, 99.2 s | ESCALATED, 169.8 s | All three model patches failed `V6_backward_compatible`; gate rejected them and production stayed safe. Prompt then clarified old/new key rewrite semantics. |
| 2 — after prompt clarification (`attempt2_prompt_fix_harness_assertion/`) | RESOLVED, 85.4 s | RESOLVED, 87.0 s | RESOLVED, 110.3 s | All three resolved; schema-drift patch passed shadow and required real operator approval (`action_hash=9a9861c81524`). Rejection path also verified: 3 rejected patches, `ESCALATED`, no promotion, production intact. |
| 3 — latest run (this directory) | RESOLVED, 79.4 s | RESOLVED, 91.0 s | ESCALATED, 93.5 s | Model proposed another incompatible fallback; shadow/policy rejected it and no production change occurred. Demonstrates model stochasticity and safe escalation. |

Attempt 2's `smoke.json` reports `ok: false` because the test driver had a harness assertion bug: after reset it compared final production specs against the **pre-chaos** inventory `v1` baseline instead of the incident baseline `v2`. The product behavior was correct (production stayed checkout `v1`, inventory `v2` after rejection; schema-drift approval and recovery succeeded). The driver was fixed after attempt 2; attempt 2's raw DB/events remain valid evidence. Attempt 3 exercised the corrected driver and ended with the real schema-drift model limitation described above.

Attempt 2 incident IDs: `INC-20261224-185451-c573` (bad deploy), `INC-20261224-185623-b7eb` (slow dependency), `INC-20261224-185757-8f89` (schema drift), `INC-20261224-185955-e88d` (rejection/escalation). All 20 incidents in the preserved attempt-2 DB verify their hash chains; all 24 in the attempt-3 DB do as well.

## Additional final-worktree checks

- `browser_result.json`: actual default `llm` path, two full bad-deploy incidents in headless Chromium, reset to healthy baseline, stale incident view cleared, no console/page/request errors. Screenshots are retained in this directory.
- `patch_identity.json`: real-Docker patch-identity E2E; unchanged patch `PROMOTE` (`action_hash=4bcb015699a1`), modified patch rejected with `P5_shadow_proof:FAIL` / hash mismatch because it reused proof `127d7ae2f7781658`; production checkout remained `v1`, inventory `v2`.
- Default server startup took about 7.1 s in attempts 2 and 3 and in the browser check.

## Files

- `attempt1_before_prompt_fix/`: driver/server logs, raw incident events, DB, `smoke.json`.
- `attempt2_prompt_fix_harness_assertion/`: driver/server logs, raw incident events, DB, `smoke.json`.
- Top level: latest attempt-3 outputs, browser result/screenshots/server log, patch-identity result, and this note.

The smoke driver is `/tmp/opencode/firebreak_actual_smoke.py`. The temporary Chrome script is `/tmp/browser_actual_llm.cjs`. No servers, containers, or networks from these checks were left running.
