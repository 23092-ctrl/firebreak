# Mission 15 — Multi-Repository AI Repair Results

**Date:** 2026-12-27  
**Model:** `opencode/big-pickle` (`opencode` 1.19.6)  
**Sandbox:** `firebreak-sandbox:m15-multi` (`sha256:f3425e2c4dfc7e013d6354bffdf0cd7cc955897bc8669ae58b4db461c3c155e9`)  
**Summary Artifact:** `results/mission15/summary.json`

---

## 1. Per-Attempt Outcomes (Unedited, Preserved)

| Target (Repo) | Attempt | Prompt Ver | Outcome / Gate | Failure Class | Targeted | Full Suite (`pids=64`) | Full Suite (`pids=256` follow-up) | Patch SHA-256 (16) | Runtime | Approved / Changed |
|---|---|---|---|---|---|---|---|---|---|---|
| `itsdangerous_year_overflow` (`pallets/itsdangerous`) | 1 | `v1` | `model_call_or_extraction_failed` | `orchestration_or_provider_failure` | — | — | — | — | 114.36 s | `false` / `false` |
| `itsdangerous_year_overflow` (`pallets/itsdangerous`) | 2 | `v2` | **`AWAIT_APPROVAL`** | `await_approval_verified` | **7/7** | **297/297** | — | `29a59d848ced0f96` | 63.66 s | `false` / `false` |
| `more_itertools_replace_empty` (`more-itertools/more-itertools`) | 1 | `v2` | **`AWAIT_APPROVAL`** | `regression_in_full_suite` (pids limit) | **6/6** | 766/767 (1 thread error) | **767/767 (+21,197 subtests)** | `7b9eeff007dc1705` | 175.52 s | `false` / `false` |
| `more_itertools_falsy_exc` (`more-itertools/more-itertools`) | 1 | `v2` | **`AWAIT_APPROVAL`** | `regression_in_full_suite` (pids limit) | **10/10** | 752/753 (1 thread error) | **753/753 (+21,169 subtests)** | `0c69e8abaa8640b1` | 95.81 s | `false` / `false` |
| `tomli_key_recursion` (`hukkin/tomli`) | 1 | `v2` | **`AWAIT_APPROVAL`** | `await_approval_verified` | **5/5** | **17/17 (+744 subtests)** | — | `a9016ddbb3a30ecb` | 48.00 s | `false` / `false` |

**Mission 15 totals:**
- **4** independent targets across **3** independent repos outside `pypa/packaging` (**4** bug categories)
- **5** total model attempts (**1** orchestration failure on `v1`, **4** generated patches on `v2`)
- **4/4** generated patches passed targeted tests and G1–G8 (`AWAIT_APPROVAL`, G7 `PENDING`)
- **2/4** passed full suite on initial `pids=64` run; **4/4** passed full suite once `pids=256` lifted the proven sandbox thread cap for `more-itertools`
- **0** approved, **0** promoted, **0** source repositories modified

## 2. Combined Missions 12–15 Generalization Summary

| Metric | M12–M14 (`pypa/packaging`) | M15 (3 new repos) | Combined Total |
|---|---|---|---|
| Independent OSS repositories | 1 | 3 | **4** |
| Pinned real-world defects | 3 | 4 | **7** |
| Total model attempts | 5 | 5 | **10** |
| Generated patches | 3 | 4 | **7** |
| Reached `AWAIT_APPROVAL` (G1–G8) | 2 | 4 | **6** |
| Passed full upstream test suite | 2 (default-selected, 427 opt-in prop. deselected) | 4 (2 at `pids=64`, 2 at `pids=256`) | **6** |
| Rejected by policy gate | 1 (`G3_patch_content` on `token`) | 0 | **1** |
| Timed out / orchestration failure | 1 timeout (M13 a1) | 1 orchestration (`v1` tool call) | **2** |
| Human approved / promoted | 0 / 0 | 0 / 0 | **0 / 0** |

## 3. Root-Cause Proof for the `more-itertools` Full-Suite Failure

Both `more-itertools` attempt-1 full suites failed solely on `TestConcurrentTee.test_concurrent_consumers`, which spawns **100 concurrent threads** (`RuntimeError: can't start new thread` at `Thread-64` under `--pids-limit 64`).

Control experiment preserved in `results/mission15/more_itertools_pids_check.json` on the **unpatched** parent commit `4aeb4338ae1407d8da9723e86da99efeb446f719`:
- `--pids-limit 64`: exit `1` (`RuntimeError: can't start new thread` at `Thread-64`)
- `--pids-limit 256`: exit `0` (`1 passed in 4.73s`)

Follow-up full-suite run on the exact preserved candidate patches at `--pids-limit 256` (`results/mission15/more_itertools_full_suite_pids256.json`):
- `more_itertools_replace_empty`: exit `0` — **`767 passed, 21197 subtests passed in 37.72s`**
- `more_itertools_falsy_exc`: exit `0` — **`753 passed, 21169 subtests passed in 37.89s`**

## 4. Technical Critique of Generated Patches

- **`itsdangerous_year_overflow` (`29a59d848ced0f96`)**: Wraps `self.timestamp_to_datetime(ts_int)` in `try/except (OverflowError, OSError, ValueError): raise BadTimeSignature("Malformed timestamp", payload=value) from None`. Functionally sound and matches upstream direction (upstream commit caught `ValueError`; later upstream commits added `OverflowError` and `OSError`).
- **`more_itertools_replace_empty` (`7b9eeff007dc1705`)**: Changes `repeat(_marker, window_size - 1)` → `repeat(_marker, window_size)` AND adds `fillvalue=_marker`. **Minor minimality note:** adding the extra `_marker` is redundant compared to upstream's `fillvalue=_marker`-only change, though functionally equivalent because `if args:` filters empty windows.
- **`more_itertools_falsy_exc` (`0c69e8abaa8640b1`)**: Cleanly replaces `raise too_long or ValueError(msg)` and `raise too_short or ValueError(...)` with explicit `is not None` checks in both `one()` and `only()`, avoiding eager `repr()` evaluation. Matches upstream intent cleanly.
- **`tomli_key_recursion` (`a9016ddbb3a30ecb`)**: Defines `MAX_KEY_PARTS: Final = sys.getrecursionlimit()` and checks `len(key) > MAX_KEY_PARTS` in `parse_key()`. Matches upstream PR #286 almost byte-for-byte.

## 5. Honest Limits

- Small sample (4 new targets across 3 repos, 7 total across 4 repos) with **one model** (`opencode/big-pickle`).
- All 4 new targets are well-scoped single-file Python library bugs (2–14 changed lines); multi-file architectural refactors and non-Python repos are NOT tested.
- Target source slices were provided verbatim in the prompt (`v2`), so this measures bounded repair generation + verification rather than open-ended repo navigation across large monorepos.
- Attempt 1 of `itsdangerous` failed due to orchestration (`v1` let OpenCode invoke bash/read tools in the wrong directory).
- Zero human approvals or promotions exist.
