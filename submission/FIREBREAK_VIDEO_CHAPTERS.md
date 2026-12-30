# Firebreak video chapters

These chapters match the genuine V2 walkthrough `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, recorded 2026-12-30). Each chapter is at least 10 seconds long and the first starts at 0:00.

## Copy-paste for YouTube description

```text
0:00 The silent-409 trap
0:24 Tampering patch, proof, and hash chain
0:44 Council trace: blocking review and revision
0:56 Evidence router: zero-model fast path
1:10 Schema drift routes back to Council
1:26 Four-target agentic repair suite
1:58 Pinned revisions, digests, and read-only Docker proofs
2:13 Benchmark and the approval boundary
```

## Detailed scene map

| Time | Chapter | On screen | Key evidence |
|---|---|---|---|
| 0:00–0:24 | The silent-409 trap | `/playground`, Tab 01, replay candidate on current and previous traffic | 25/25 current green, then 25/25 silent 409s; Firebreak shadow rejects; production changes zero |
| 0:24–0:44 | Tampering patch, proof, and hash chain | `/playground`, Tabs 02–03 | One-byte tamper fails proof binding; forbidden token fails content gate; flipping approval breaks downstream hash chain |
| 0:44–0:56 | Council trace: blocking review and revision | `/traces?id=council-slow_dependency-300` | Five recorded model calls, triage → remediation → reviewer `REVISE` → `ACCEPT`, hash chain verified |
| 0:56–1:10 | Evidence router: zero-model fast path | `/traces?id=routed-slow_dependency-300` | `fast_latency` route, zero model calls, 38 s recovery |
| 1:10–1:26 | Schema drift routes back to Council | `/traces?id=routed-schema_drift-300` | Missing `qty` evidence, four calls, routed 6 calls vs Council 14 |
| 1:26–1:58 | Four-target agentic repair suite | `/agentic` four selectable cases | 4/4 verified targets across 3 repos; 12 role calls; 1,834 full-suite Docker tests; every target `AWAIT_APPROVAL`, approved=false, source unchanged |
| 1:58–2:13 | Pinned revisions, digests, and read-only Docker proofs | `/mission15` | Parent commit, oracle commit, patch digest, clean-room Docker suites, read-only workspaces unchanged |
| 2:13–2:32 | Benchmark and the approval boundary | `/` Run 8 table, hero, pipeline rail | Firebreak 15/15 expected outcomes, zero unsafe actions; naive 6/15 with six unsafe patches; no approval without proof |

## Notes

- The video ends at 151.72 s (`2:31.72`); the final chapter line says `2:13` because YouTube displays timestamps as `m:ss`.
- The V2 **does** show the `/agentic` four-target selector and the final workspace published as commit `de42dfb`.
- The earlier 120.16 s fallback video is preserved unchanged for provenance but is superseded by V2.
- Do not paste expired tunnel URLs into the description or chapters.
