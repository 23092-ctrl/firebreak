# Firebreak Patch Gate

Firebreak Patch Gate is the verification layer for code changes produced by an AI coding agent
(Cursor, Copilot, Claude Code, a local model) or a human operator. It accepts a normal git unified
diff, including multi-file changes, and decides whether the change is eligible for human approval.
It never writes a candidate back to the source repository.

## What it does

1. Strictly parses a unified diff. Only modifications to existing `.py` files are accepted; new
   files, deletes, renames, copies, mode changes, binary patches, quoted paths and path traversal
   are rejected.
2. Checks every touched path against the explicit `allowed_paths` list, the policy patch-size limit
   and forbidden added-line patterns.
3. Clones the exact base commit into a disposable temporary directory and applies the diff there
   with `git apply`.
4. Runs explicit allowlisted pytest node IDs in the disposable Docker sandbox (`--network none`,
   read-only root/workspace, non-root user, dropped capabilities, no-new-privileges, pids/memory/CPU
   limits) unless the explicitly unsafe host mode is requested.
5. Binds the test proof to the exact base commit and applied diff hash, records a hash-chained
   SQLite incident, and stops at `AWAIT_APPROVAL` or `REJECT`. Promotion to the source repository
   is out of scope.

The sandbox is the same fail-closed implementation used by `firebreak.repo_guard`; the Docker
daemon and host are trusted, so this is containment rather than a kernel-level multi-tenant sandbox.

## Run it

```bash
# Installed console entry point (or use: .venv/bin/python -m firebreak.patch_gate --spec spec.json)
firebreak-patch-gate --spec path/to/spec.json --out-dir results/patch_gate
```

A spec contains the repository, base ref, allowlisted test node IDs, allowed source paths, optional
`pythonpath` (for `src/` layouts), and one or more candidate diffs:

```json
{
  "repo": "/path/to/clone",
  "base_ref": "HEAD",
  "tests": ["tests/test_example.py::test_regression"],
  "allowed_paths": ["src/package/module.py", "src/package/other.py"],
  "pythonpath": "src",
  "candidates": [
    {"id": "agent-attempt-1", "patch": "diff --git a/... b/...\n...", "source": "coding agent"}
  ]
}
```

The run requires a failing baseline on the allowlisted tests. A candidate that passes all of them is
`AWAIT_APPROVAL`; any policy failure or test failure is `REJECT`. The source repository fingerprint
is checked before and after the run.

## Real OSS regression evidence

`scripts/real_oss_patch_gate.py` exercises the gate against the real `pypa/packaging` repository at
upstream fix commit `f91ea7931fa551eb498ca2cdf5644dbbf20bcbc6` (PR #1554, "defer formatting parse
exception messages"), which modifies two source files. The upstream regression tests are overlaid on
the parent commit as the test oracle; the candidate source patch is withheld until the gate runs.

Observed on 2026-12-26 with Docker isolation (Python 3.14 sandbox, image
`firebreak-sandbox:pytest-9.2.0`):

| Candidate | Changed files | Baseline | Gate result |
|---|---|---|---|
| `upstream-complete` | `src/packaging/markers.py`, `src/packaging/requirements.py` | 2/2 allowlisted tests failing | **AWAIT_APPROVAL**, 2/2 passed |
| `upstream-partial` | `src/packaging/markers.py` only | 2/2 allowlisted tests failing | **REJECT**, 1/2 passed |

Source repository unchanged, temporary clones removed, and both incident chains verify. Evidence:
`results/real_oss_patch_gate/latest.json`, `test_oracle.patch`, and `upstream_source_fix.patch`.
Reproduce from an existing clone:

```bash
.venv/bin/python scripts/real_oss_patch_gate.py --repo /tmp/firebreak-m9-oss/packaging
```

## GitHub Action wrapper

The repository root is also a composite Action. It installs Firebreak, runs the same deterministic
Patch Gate with Docker isolation by default, writes a step summary, and fails when any candidate is
`REJECT` (or when the spec/gate run is malformed). It does not approve, promote, or merge anything.

```yaml
- uses: actions/checkout@v4
- uses: <owner>/<repo>@main          # or ./ when calling the action in the same repo
  with:
    spec-path: .firebreak/gate-spec.json
    out-dir: firebreak-patch-gate
```

Outputs are `passed`, `decisions`, and `artifact`. The wrapper is tested locally through
`tests/test_action_gate.py` with host isolation; it has **not** been exercised on GitHub-hosted
runners. `.github/workflows/firebreak-checks.yml` runs the non-Docker test suite only.

## Honest limits

- The demonstrated OSS candidate is the **human-authored upstream fix**, not AI-generated output.
  It proves the multi-file gate on a real repository and real regression tests; it does not prove a
  model can solve real OSS bugs unaided.
- The oracle tests are the upstream regression tests overlaid on the parent commit; this is a
  controlled regression demonstration, not an independent audit of `pypa/packaging`.
- Only one external repository has been exercised. Only existing `.py` files can be changed.
- No live deployment, live GitHub delivery or independent human validation was performed.
