# Mission 14 — Evidence Closure Report

**Date:** 2026-12-27  
**Sandbox Dockerfile:** `docker/sandbox-pypa.Dockerfile` (separate from historical `docker/sandbox.Dockerfile`, which remains untouched)  
**Sandbox Image:** `firebreak-sandbox:pypa-full`  
**Image ID:** `sha256:58a2e306216caa6d77f27f108aa70dcdfe070252b127af1cacabffecd316b4fe`  
**Runner Script:** `scripts/mission14_evidence_closure.py`  
**Artifact Directory:** `results/mission14_evidence_closure/`

---

## 1. Objective

Resolve the Mission 12/13 full-suite collection gap without modifying historical artifacts or weakening Patch Gate security rules.

In Mission 12 and Mission 13, the original sandbox image `firebreak-sandbox:pytest-9.2.0` installed only `pytest==9.2.0`, causing **20 modules** to abort during pytest collection (`ModuleNotFoundError: hypothesis`, `pretend`, etc.).

---

## 2. Pinned Reproducible Sandbox Dependencies

Exact versions installed in `docker/sandbox-pypa.Dockerfile` (`python:3.14-slim`, non-root user `65534:65534`, `HYPOTHESIS_STORAGE_DIRECTORY=/tmp/hypothesis`):

| Package | Pinned Version |
|---|---|
| `pytest` | `9.2.0` |
| `iniconfig` | `2.3.1` |
| `pluggy` | `1.7.0` |
| `Pygments` | `2.21.1` |
| `hypothesis` | `6.179.0` |
| `sortedcontainers` | `2.4.0` |
| `pretend` | `1.0.9` |
| `tomli_w` | `1.2.0` |
| `coverage` | `7.18.1` |

Note: `pytest==9.2.0` pulls `packaging==26.4` into site-packages. To guarantee the candidate checkout is tested instead of site-packages, the runner passes `PYTHONPATH=/workspace/src` and asserts `packaging.__file__` begins with `/workspace/src/`. Both runs recorded **`candidate_code_imported: true`**.

Container isolation flags used for both runs:
- `--network none`
- `--read-only` root filesystem and read-only bind mount at `/workspace`
- `--user 65534:65534`
- `--cap-drop ALL`
- `--security-opt no-new-privileges:true`
- `--pids-limit 64`
- `--memory 1024m --memory-swap 1024m`
- `--cpus 1.0`
- `--ulimit nofile=256:256`
- `--tmpfs /tmp:rw,noexec,nosuid,size=128m`

---

## 3. Initial Run Note (OOM Before Fix)

An initial attempt with `--memory 512m` and base64-encoded JUnit XML over stdout reached `[100%]` (all passing dots, empty stderr) before receiving exit code `247` (`SIGKILL`) while serializing the 62k-test XML report in memory. The runner was updated to parse `/tmp/report.xml` inside the container into compact JSON counts and raise the disposable container limit to `--memory 1024m` / `/tmp` `128m`. No test, assertion, or gate rule was modified.

---

## 4. Verified Full-Suite Closure Results

| Target / Attempt | Patch SHA-256 | Oracle Match | Imported Path Check | Result (stdout) | JUnit Counts | Duration | Approved / Changed |
|---|---|---|---|---|---|---|---|
| `wheel_name_newline` (M12 attempt-2) | `61b55c89f55cd273f6ac53164530092e09a5ad38b9d0a74ee292cdfbf72d0ab4` | `true` (`1da77fe9...`) | `true` (`/workspace/src/...`) | **`62334 passed, 427 deselected in 145.98s`** | `total=62334, passed=62334, failed=0, errors=0, skipped=0` | `159.12 s` | `approved=false`, `source_repo_changed=false` |
| `metadata_utf8_charset` (M13 attempt-1) | `f6f1889766384a92449c226e3a2a5ba7b05320213bce4fd676a7257b7e09ec00` | `true` (`56f60d6d...`) | `true` (`/workspace/src/...`) | **`62317 passed, 427 deselected in 145.09s`** | `total=62317, passed=62317, failed=0, errors=0, skipped=0` | `157.07 s` | `approved=false`, `source_repo_changed=false` |
| `specifier_arbitrary_spaced` (M13 attempt-2) | `e7a94934543fa785d420c42addade67d9536799a8d5564870946a1e673627083` | Not executed | — | **NOT RUN** — blocked by `G3_patch_content` (`token` identifier) | — | — | `approved=false`, `REJECT/ESCALATED` |

### Disclosure on `427 deselected`
`pypa/packaging`'s upstream `pyproject.toml` configures:
```toml
addopts = [..., "-m", "not property", ...]
markers = ["property: property-based tests (opt-in)"]
```
All 427 deselected tests are upstream's **opt-in Hypothesis property-based tests**. They were not executed in this default `pytest tests` pass. All **default-selected** upstream tests (`62,334` and `62,317`, with `xfail_strict = true` and `filterwarnings = ["error"]`) passed cleanly with zero failures, errors, or skips.

---

## 5. Artifact Checksums

| File | SHA-256 |
|---|---|
| `results/mission14_evidence_closure/summary.json` | `fede8e056c23452b235906880fe66e20bb515fcb05d6d1fcff6ff4c8eeb5d036` |
| `results/mission14_evidence_closure/wheel_name_newline/result.json` | `23d2d9c58dab07999eaf5fb8a8f2c2070caf2757eb28146d75a4f7c9b3923718` |
| `results/mission14_evidence_closure/metadata_utf8_charset/result.json` | `84618a085eaa002b36d886234d0816b54f3a949b527efd6c040134e588220d84` |

---

## 6. Historical Honesty Boundary Preserved

- The original Mission 12 verifier claim `bigpickle_full_suite` (**"The full pypa/packaging test suite passed after Big Pickle attempt 2"** evaluated against the preserved Mission 12 artifact `results/mission12_big_pickle_trial/attempt-2/attempt_result.json`) **intentionally remains `CONTRADICTED`** because the original Mission 12 sandbox lacked `hypothesis` and `pretend`.
- A separate verifier claim `mission14_full_suite_closure` verifies the new Mission 14 closure artifact (`results/mission14_evidence_closure/summary.json`), while explicitly disclosing the 427 deselected opt-in `property` tests and the fact that `specifier_arbitrary_spaced` was not executed.
- Neither `wheel_name_newline` nor `metadata_utf8_charset` was approved or promoted. Both remain at `AWAIT_APPROVAL`.
