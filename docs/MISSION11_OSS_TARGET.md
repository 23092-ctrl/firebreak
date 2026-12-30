# Mission 11 — Real OSS Target

**Selected regression:** `pypa/packaging` parse-exception initialization regression  
**Repository:** https://github.com/pypa/packaging  
**License:** BSD-2-Clause AND Apache-2.0  
**Upstream fix:** `f91ea7931fa551eb498ca2cdf5644dbbf20bcbc6` (PR #1554, "fix: defer formatting parse exception messages")  
**Regression base (parent):** `dec6213e562b69ffb680d5b9a82a899fafe4dc02`  
**Deterministic test oracle:** `70dd0a1cb72caeea96063b3fe22bcf619bccc0e3` — parent plus only the two upstream regression test files from the fix commit, with fixed commit metadata; no production fix is included.

## Why this target

- Genuine public OSS source (`packaging`, a widely used dependency-specification library), not a synthetic repository.
- The defect requires coordinated changes in two existing source files:
  - `src/packaging/markers.py` — `InvalidMarker`
  - `src/packaging/requirements.py` — `InvalidRequirement`
- Two real upstream regression tests fail at the oracle base and pass after the upstream fix:
  - `tests/test_markers.py::TestMarker::test_invalid_marker_defers_argument_formatting`
  - `tests/test_requirements.py::TestRequirementParsing::test_error_subclass_can_initialize_context`
- No secrets, production access, network service, or dangerous exploit is involved.
- The regression is reproducible in the existing Docker sandbox with `PYTHONPATH=src`.

## Reproduction

```bash
# Existing local clone of pypa/packaging at the relevant history
.venv/bin/python scripts/mission11_ai_oss.py baseline \
  --repo /tmp/firebreak-m9-oss/packaging
```

Observed baseline (see `results/mission11_ai_oss/baseline_proof.json` and `target.json`):

| Item | Result |
|---|---|
| Allowlisted tests | 7 total: 2 regression failures + 5 existing passes |
| Regression failures | `test_invalid_marker_defers_argument_formatting`, `test_error_subclass_can_initialize_context` |
| Baseline exit code | non-zero |
| Sandbox | Docker `firebreak-sandbox:pytest-9.2.0`, `--network none`, read-only, non-root, caps dropped |
| Oracle commit | `70dd0a1cb72caeea96063b3fe22bcf619bccc0e3` |

## Meaningful remediation challenge

The two exception classes eagerly format `str(self)` during initialization and store
`self.message`. The regression tests exercise deferred formatting and a subclass whose
`__str__` requires subclass state initialized after `super().__init__`. A repair must address
both classes consistently while preserving custom `message=`, `source`, `span`, existing
tests, and pickling. The model is given the regression tests and production source context,
but is not given the upstream source fix.
