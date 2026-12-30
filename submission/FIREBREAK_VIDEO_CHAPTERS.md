# Firebreak video chapters

These chapters match the preserved fallback video `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, recorded 2026-12-29). Each chapter is at least 10 seconds long for YouTube chapter eligibility, and the first starts at 0:00.

## Copy-paste for YouTube description

```text
0:00 The silent-409 trap
0:24 Tampering patch, proof, and hash chain
0:44 Council trace: blocking review and revision
0:56 Evidence router: zero-model fast path
1:10 Schema drift routes back to Council
1:26 Four real OSS defects, still awaiting approval
1:40 Benchmark and the approval boundary
```

## Detailed scene map

| Time | Chapter | On screen | Key evidence |
|---|---|---|---|
| 0:00–0:24 | The silent-409 trap | `/playground`, Tab 01, replay candidate on current and previous traffic | 25/25 current green, then 25/25 silent 409s; Firebreak shadow rejects; production changes zero |
| 0:24–0:44 | Tampering patch, proof, and hash chain | `/playground`, Tabs 02–03 | One-byte tamper fails proof binding; forbidden token fails content gate; flipping approval breaks downstream hash chain |
| 0:44–0:56 | Council trace: blocking review and revision | `/traces?id=council-slow_dependency-300` | Five recorded model calls, triage → remediation → reviewer `REVISE` → `ACCEPT`, hash chain verified |
| 0:56–1:10 | Evidence router: zero-model fast path | `/traces?id=routed-slow_dependency-300` | `fast_latency` route, zero model calls, 38 s recovery |
| 1:10–1:26 | Schema drift routes back to Council | `/traces?id=routed-schema_drift-300` | Missing `qty` evidence, four calls, routed 6 calls vs Council 14 |
| 1:26–1:40 | Four real OSS defects, still awaiting approval | `/mission15` | Four pinned defects across three repos, full suites passed, every patch `AWAIT_APPROVAL`, zero approvals, zero source changes |
| 1:40–2:00 | Benchmark and the approval boundary | `/` Run 8 table, hero, pipeline rail | Firebreak 15/15 expected outcomes, zero unsafe actions; naive 6/15 with six unsafe patches; fatal limit: no approval without proof |

## Notes

- The video ends at 120.16 s (`2:00.16`); the final chapter line says `1:40` because YouTube displays timestamps as `m:ss`.
- The fallback video does **not** show the `/agentic` four-target selector or the final local security/browser-test changes. If a genuine V2 is recorded, replace these chapters with the V2's real timestamps.
- Do not paste expired tunnel URLs into the description or chapters.
