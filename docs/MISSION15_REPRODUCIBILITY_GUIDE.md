# Mission 15 — Clean-Room Reproducibility Guide

**Scope:** reproduce the preserved Mission 15 repair-benchmark validation from a fresh working directory without trusting the original `/tmp` trees or result files.

**Script:** `scripts/mission15_cleanroom.py`
**Preserved outcome:** `results/mission15/cleanroom_result.json` and `results/mission15/cleanroom.stdout.log`
**Image:** `firebreak-sandbox:m15-cleanroom` built from `Dockerfile.sandbox` (same image ID recorded in `cleanroom_result.json`).

## What the clean-room run proves

1. `.sandbox-inject` is recreated from `scripts/mission15_cleanroom.py` and the sandbox image is built fresh from `Dockerfile.sandbox` with pinned `requirements-sandbox.txt`.
2. All four upstream repositories are freshly cloned from GitHub at the pinned commits in `results/mission15/manifest.json` — nothing is copied from `/tmp/firebreak-m15-oss`.
3. `mission15_benchmark.cmd_prepare()` regenerates the oracle data by running each baseline and upstream-fix revision in the sandbox.
4. Each preserved `generated.patch` is replayed through the real Patch Gate with the pinned sandbox and full upstream suite:
   - its SHA-256 must equal the digest recorded in that attempt's `attempt_result.json`;
   - the gate must return `AWAIT_APPROVAL` with every non-G7 check passing and no approval/source change;
   - the full suite must pass at `pids_limit=256` (required for the two `more-itertools` `TestConcurrentTee` targets whose unpatched baseline needs 100+ threads).
5. The result is written as JSON and includes per-target patch digests, gate decisions, and full-suite summaries; `all_ok` is `true` only when all four pass.

Clean-room reproduction does **not** re-run the stochastic model call. It validates the preserved patch artifacts, oracle behavior, gates, and full test suites deterministically.

## Command

Run from the repository root with Docker available and network access to GitHub:

```bash
.venv/bin/python scripts/mission15_cleanroom.py
```

The script writes `cleanroom_result.json` into its temporary workdir and prints the path. To preserve a run's artifacts into the repository result set, copy that file:

```bash
cp <printed-workdir>/cleanroom_result.json results/mission15/cleanroom_result.json
```

The final archived run was executed in `/tmp/firebreak-m15-cleanroom-20261228c` and copied into:

- `results/mission15/cleanroom_result.json`
- `results/mission15/cleanroom.stdout.log`

## Expected result

- `prepare_ok`: `true`
- 4 replay entries, all `gate_ok`: `true`
- `gate_decision`: `AWAIT_APPROVAL` for all 4
- full-suite passed counts: `297`, `767`, `753`, `17` (the last two only after `pids_limit=256`)
- `all_ok`: `true`
- zero approvals, zero source-repository writes

## Why the pid-limit override is part of the proof

`more-itertools`'s `TestConcurrentTee.test_concurrent_consumers` starts 100 threads. The benchmark runner initially used Docker `--pids-limit 64`; the unpatched parent therefore failed with `RuntimeError: can't start new thread` at `Thread-64`, and the patched full suite reached 766/767 and 752/753. `results/mission15/more_itertools_pids_check.json` records the controlled comparison: unpatched parent fails at 64 and passes at 256. Re-running the same patched trees at 256 yields 767 and 753 passes. This is an environment/resource limit, not a product-code or patch failure.

## Portability notes

- Set `FIREBREAK_M15_SANDBOX_IMAGE` to override the sandbox image tag used by `scripts/mission15_benchmark.py`; `scripts/mission15_cleanroom.py` builds and uses its own tag by default.
- Docker must be running; the script uses `--network none` inside test containers and only network access for building/cloning on the host.
- Python needs only the repository's `.venv` dependencies plus the Docker CLI.
- No model credentials, API keys, or human approvals are required.
