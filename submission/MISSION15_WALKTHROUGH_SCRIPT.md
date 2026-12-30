# Mission 15 — Live Walkthrough Script (~113 seconds)

**Companion video:** `submission/MISSION15_WALKTHROUGH.mp4` (1440×900 H.264 + synthesized AAC narration). Recorded live from the local read-only judge server at `http://127.0.0.1:8765/mission15` and `/api/verify?claim=mission15_multi_repo` using headed Chromium under Xvfb and real-time `ffmpeg -f x11grab` screen capture. No slideshow frames or fabricated states.

| Time | Live page / action | Narration / key point |
|---|---|---|
| 0:00–0:16 | `/mission15` top of page | Firebreak Mission 15 tests whether autonomous repair generalizes beyond one repository: 4 pinned defects across 3 projects outside pypa/packaging, every candidate awaiting real human approval. |
| 0:16–0:29 | Claim verifier section | The page is loaded live from `/api/mission15`; KPIs show 4 targets, 4 patches, 0 approvals, 0 source changes. |
| 0:29–0:42 | Pinned targets table | The claim verifier is not a stored verdict: the backend re-hashes patches, attempt/gate results, and clean-room artifacts before recomputing `mission15_multi_repo` as VERIFIED. |
| 0:42–0:55 | Target rows and patch diffs | Every patch reached `AWAIT_APPROVAL` with deterministic checks passing; the model never edits source repos and cannot approve or merge its own work. |
| 0:55–1:15 | Thread-limit control / clean-room card | Initial more-itertools full-suite failures were caused by Docker `--pids-limit 64` blocking the 100-thread TestConcurrentTee test; at pids 256 the same patches pass 767 and 753 tests. |
| 1:15–1:32 | Clean-room replay and disclosed limits | Clean-room replay rebuilt the sandbox, freshly cloned upstream repos, replayed preserved patch bytes, and passed every gate/full suite with matching SHAs. |
| 1:32–1:53 | `/api/verify?claim=mission15_multi_repo` raw JSON | The judge and verifier are GET-only/read-only: no approvals, promotions, fabricated deployment, or host secrets; the public claim is bounded to these 4 targets and discloses the pid-limit correction. |

## Re-record

```bash
PORT=8765 .venv/bin/python -m firebreak.judge
# then capture http://127.0.0.1:8765/mission15 and /api/verify?claim=mission15_multi_repo
```
