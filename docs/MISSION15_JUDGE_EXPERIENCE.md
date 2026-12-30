# Mission 15 — Judge Experience & Live Walkthrough

## What a judge sees

- **`/mission15`** — read-only public page loaded live from **`/api/mission15`**. It shows:
  - headline KPIs: 4 targets, 3 independent repositories, 5 attempts, 4 generated patches, 4 `AWAIT_APPROVAL`, 0 approved, 0 source repos changed;
  - the recomputed `mission15_multi_repo` claim (`VERIFIED`) with its measured predicates;
  - per-target table with pinned repo/commit reference, baseline vs upstream-fix oracle results, selected attempt, targeted test result, gate decision, effective full-suite count, and patch SHA-256 prefix;
  - thread-limit control showing unpatched-parent pids 64 failure vs pids 256 pass, and patched full-suite runs at pids 256;
  - clean-room replay summary (`all_ok: true`, `prepare_ok: true`, image ID, per-target gate/full-suite results);
  - selected patch diffs and explicitly disclosed limits.
- **`/api/mission15`** — GET-only JSON, sanitized for public release; any mutation returns `405`.
- **`/api/verify?claim=mission15_multi_repo`** — recomputes the claim from preserved artifacts on every request. It re-hashes each preserved patch plus the attempt result, gate result, manifest, summary, pids control files, and clean-room result, and requires:
  - 4 targets across 3 repositories;
  - 4 generated patches matching their recorded attempt digests;
  - all deterministic G1–G8 checks pass except G7 human approval, which stays pending;
  - zero approvals and zero source changes;
  - all targeted tests pass;
  - all four full upstream suites pass (with the two more-itertools targets using the pids=256 rerun after the controlled 64-pid failure proof);
  - clean-room replay `all_ok: true` with matching preserved patch digests.
- **`/api/workflow`** — includes the same Mission 15 summary alongside the Mission 14 workflow.
- **Navigation:** links appear in the `/judge` and `/workflow` headers and raw-evidence endpoint lists.

## Disclosed honesty boundaries

- The result is bounded to **4 single-file defects, 3 repositories, 1 model** (`opencode/big-pickle`); no broad monorepo-repair claim is made.
- The model received relevant source slices and upstream test failure output in its prompt; open-ended large-repository retrieval is not tested.
- The initial more-itertools full suites failed because Docker `--pids-limit 64` could not start the 100-thread `TestConcurrentTee` test. A control run on the unpatched parent proved the environment cause; at `--pids-limit 256` the same preserved patches pass 767 and 753 tests.
- Clean-room reproduction replays the preserved patch bytes and rebuilt environment deterministically; it does not rerun the stochastic model call.
- No candidate patch was approved, promoted, merged, or written to any source repository.

## Recorded genuinely live walkthrough

- Video: `submission/MISSION15_WALKTHROUGH.mp4` (H.264 1440×900 + AAC narration, ~113 s).
- Capture method: the real local judge server was started (`PORT=8765 .venv/bin/python -m firebreak.judge`), Chromium was driven live against `http://127.0.0.1:8765/mission15` and `/api/verify?claim=mission15_multi_repo` under Xvfb, and the actual display was captured in real time with ffmpeg `x11grab`. Narration was synthesized with `espeak` and muxed into the recording; no screenshot slideshow or fabricated page state was used.
- Script/timing table: `submission/MISSION15_WALKTHROUGH_SCRIPT.md`.
- Video SHA-256: `c0ed0a95396b01cbae187864f957dec72c84b75a61cf7aa66fe46c1be329791d` (verify after any re-record).

## Container smoke (final image `firebreak-judge:m15`, ID `sha256:d6346206661bfc7b699a727b4daa435fc006c180bb702dfc7f2c450131dc551f`)

Built with `docker build -t firebreak-judge:m15 .` and run read-only as UID `65534` (`--read-only`, no extra capabilities). Verified:
`/mission15` → `200`; `/api/mission15` → `200` (4 targets, clean-room `all_ok=true`, claim `VERIFIED`, 0 host-path leaks); `/api/verify?claim=mission15_multi_repo` → `VERIFIED` with effective suite counts `297/767/753/17`; `POST /api/mission15` → `405`.

## Test coverage added

`tests/test_judge.py` now covers `/mission15` rendering marker, `/api/mission15` read-only status and mutation rejection (`405`), the expanded 8-claim allowlist, `mission15_multi_repo` verdict/measured fields (including effective full-suite counts), and the Mission 15 summary inside `/api/workflow`.
