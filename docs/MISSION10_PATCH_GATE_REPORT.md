# Mission 10 — Multi-file Patch Gate and real OSS regression

**Date:** 2026-12-26  
**Scope:** product capability upgrade toward a Zyrelyx-competitive AI-coding-agent verification layer.  
**Classification after this mission:** **credible local prototype with a real multi-file OSS gate demo; still not a proven winner.**

## Problem addressed

Mission 9's honest Priority C blocker was that candidate handling was limited to one hard-coded
fixture file. Coding agents emit standard git diffs that often touch multiple files. Firebreak now
has a product-shaped integration surface for those diffs: `firebreak/patch_gate.py`.

## What was implemented

- `firebreak/patch_gate.py`:
  - strict unified-diff parser for existing `.py` files only;
  - rejects new files, deletes, renames, copies, binary patches, mode changes, quoted/unsafe paths,
    duplicate blocks and malformed headers;
  - checks all touched files against explicit `allowed_paths`, the policy patch-size limit and
    forbidden added-line patterns;
  - applies the candidate only inside a disposable clone of the exact base commit;
  - runs explicit allowlisted pytest node IDs, with optional `pythonpath` for `src/` layouts, in
    the existing Docker sandbox (network none, read-only root/workspace, non-root, caps dropped,
    no-new-privileges, pids/memory/CPU limits);
  - binds test proof to the applied diff hash and exact base commit, records a hash-chained
    incident, and stops at `AWAIT_APPROVAL` or `REJECT`; never changes the source repository.
- Installable CLI entry point: `firebreak-patch-gate = "firebreak.patch_gate:main"`.
- `tests/test_patch_gate.py`: 5 tests covering parser rejection, safe multi-file acceptance,
  partial-patch rejection, test-file modification rejection, source immutability and chain checks.
- `scripts/real_oss_patch_gate.py`: reproducible real-OSS regression harness.
- `docs/PATCH_GATE.md`: product usage, evidence and limits.

## Real OSS result

Repository: `https://github.com/pypa/packaging` (BSD-2-Clause AND Apache-2.0).  
Upstream fix: `f91ea7931fa551eb498ca2cdf5644dbbf20bcbc6` (PR #1554, "fix: defer formatting parse
exception messages"), touching two source files. Parent: `dec6213e562b69ffb680d5b9a82a899fafe4dc02`.
The upstream regression test files were overlaid on the parent to create oracle commit
`70dd0a1cb72caeea96063b3fe22bcf619bccc0e3`; the source fix was withheld until the gate ran.

| Candidate | Changed files | Baseline | Result |
|---|---|---|---|
| `upstream-complete` | `src/packaging/markers.py`, `src/packaging/requirements.py` | 2/2 allowlisted regression tests failing | **AWAIT_APPROVAL**, 2/2 passed |
| `upstream-partial` | `src/packaging/markers.py` only | 2/2 allowlisted regression tests failing | **REJECT**, 1/2 passed |

- Docker isolation enforced; source repository unchanged; temporary clones removed.
- Both incidents: 10-event hash chains verify; heads
  `f7e27f651f75c30b72202d039c735090a65af35c092fe571c70253db519b881f` (complete) and
  `9bdbc75600124f1be3c14dfb140a8de189616d887e790fbc1af026297ed98ee5` (partial).
- Artifact: `results/real_oss_patch_gate/latest.json` (`fcc16d2a8834799bcf906058b62be4fc14534fda467b7611504fdcf589a77b78`).
- Saved test oracle and upstream source patch: `results/real_oss_patch_gate/test_oracle.patch`,
  `results/real_oss_patch_gate/upstream_source_fix.patch`.

## Verification

- Full suite: `.venv/bin/python -m pytest -q` → **126 passed in 613.53 s** (111 unmarked + 15 Docker), log at `results/real_oss_patch_gate/mission10_pytest.log`.
- Real OSS script run time: 11.67 s; container image
  `firebreak-sandbox:pytest-9.2.0` (`sha256:9a60517cd7e52f98abab6d3b7c896ca3a8ff143e2c2bde5da831436470a4c4a0`).
- Source hashes:
  - `firebreak/patch_gate.py` `a0aaa44aa80b06879525f373ddd08a510b018d2b3a9d2bb2e9cbdfc3a323d281`
  - `firebreak/repo_guard.py` `a11bfeac32e671cfdba741b66940989f6edfeb50c3b73d1772a3f23e61f66a6e`
  - `scripts/real_oss_patch_gate.py` `21f3972fc498c35115174f50f7ed5f2ada9bdeafe9d8161572dc231c05633a55`
  - `tests/test_patch_gate.py` `e667a7f77b2b9c5ee2c62b26dd22aa38cd79d3e72e4014e1b2e542b393b72343`

## Honest limits and remaining gaps

1. The real OSS candidate is the **human-authored upstream fix**, not AI-generated output. It proves
   the gate on a real two-file repository/regression; it does not prove a model can solve real OSS
   bugs unaided.
2. One external repository, two allowlisted tests, one controlled regression. No broad OSS corpus.
3. Only existing `.py` files can be modified; no new files, test changes or non-Python languages.
4. The oracle test overlay was created by this harness; no maintainer or independent reviewer
   validated this specific gated run.
5. Docker daemon/host remain trusted; no public deployment, live GitHub test, or independent audit.
6. No current-source engine benchmark was rerun; Run 8 remains historical pre-Mission-9 evidence.
