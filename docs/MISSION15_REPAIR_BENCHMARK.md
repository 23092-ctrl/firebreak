# Mission 15 — Multi-Repository Repair Benchmark Specification

**Date:** 2026-12-27  
**Manifest:** `results/mission15/manifest.json`  
**Runner:** `scripts/mission15_benchmark.py`  
**Sandbox Dockerfile:** `docker/sandbox-m15.Dockerfile`  
**Sandbox Image:** `firebreak-sandbox:m15-multi` (`sha256:f3425e2c4dfc7e013d6354bffdf0cd7cc955897bc8669ae58b4db461c3c155e9`)  
**Pinned Sandbox Packages:** `pytest==9.2.0`, `iniconfig==2.3.1`, `pluggy==1.7.0`, `Pygments==2.21.1`, `freezegun==1.5.5`, `python-dateutil==4.0.0`, `tzdata==2026.6`  
**Model / Provider:** `opencode/big-pickle` (`opencode` 1.19.6)

---

## 1. Selection Criteria

To test whether Firebreak generalizes beyond `pypa/packaging`, Mission 15 selects **4 real, non-trivial upstream defects across 3 independent open-source repositories** covering 4 distinct bug categories:

- Clear permissive licenses (`BSD-3-Clause`, `MIT`).
- Pinned parent commit SHA and separate upstream test-overlay commit (oracle builds parent + upstream regression tests only; production fix never shown to the model).
- Deterministic baseline reproduction in Docker (`--network none`, `--read-only`, `65534:65534`, `--cap-drop ALL`, `no-new-privileges`).
- Upstream fix independently verified to turn all selected regression tests green.

## 2. Target Matrix

| Target ID | Repository (License) | Category | Parent SHA | Fix / Reference | Allowed File | Baseline | Upstream Fix Oracle |
|---|---|---|---|---|---|---|---|
| `itsdangerous_year_overflow` | `pallets/itsdangerous` (`BSD-3-Clause`) | Exception handling / timestamp boundary | `3b762645dab2250933311f8612989a4075100659` | `37f09970fa32...` | `src/itsdangerous/timed.py` | 6/7 passed (1 failed) | 7/7 passed |
| `more_itertools_replace_empty` | `more-itertools/more-itertools` (`MIT`) | Iterator sentinel padding | `4aeb4338ae1407d8da9723e86da99efeb446f719` | `af341af7fd98...` (#1336) | `more_itertools/more.py` | 4/6 passed (2 failed) | 6/6 passed |
| `more_itertools_falsy_exc` | `more-itertools/more-itertools` (`MIT`) | Truthiness & lazy evaluation | `9ed3dbb0ae527230cd156d91d0af305478558fba` | `def2dabea858...` | `more_itertools/more.py` | 6/10 passed (4 failed) | 10/10 passed |
| `tomli_key_recursion` | `hukkin/tomli` (`MIT`) | Parser DoS / resource limit | `c20c49113890c226ffb27a67befe20d14fcf0c73` | `e1fdb94bc998...` (PR #286) | `src/tomli/_parser.py` | 4/5 passed (1 failed) | 5/5 passed |

## 3. Protocol

1. Oracle construction applies **only** upstream test-file changes on top of the clean parent commit.
2. Each model attempt runs in a bounded subprocess with immutable per-attempt artifact capture (`request.json`, `prompt.txt`, `raw_opencode_stdout.jsonl`, `raw_opencode_stderr.txt`, `raw_model_response.txt`, `response_metadata.json`, `model_edits.json`, `generated.patch`, `generation.json`, `gate_result.json`, `attempt_result.json`, `full_suite.*.log`).
3. Patches are serialized deterministically from exact JSON edits and evaluated by the real `firebreak.patch_gate.run_patch_gate()` (G1–G8, Docker sandbox).
4. Passing (`AWAIT_APPROVAL`) patches then run the repository's full `tests` directory in the pinned Docker sandbox.
5. No patch is ever approved or promoted automatically.
