# Firebreak Gate Certificate

A Gate Certificate is a portable proof card for one Firebreak Patch Gate run.
It lets a reviewer or CI job verify the gate artifact offline without trusting
the Judge Portal or an AI model.

## What it proves

The certificate is written beside the gate artifact as `gate_certificate.json`.
Verification recomputes and checks:

- the SHA-256 digest of the gate result file;
- the tested base commit and the source-repository-unchanged flags;
- each candidate's patch SHA-256 and short patch hash;
- changed-file lists and changed-file digest metadata;
- every gate check status, including `G7_approval: PENDING`;
- that every candidate has `approved: false` and `source_repo_changed: false`;
- the incident database digest and the full event hash chain from the
  preserved SQLite database;
- that the chain head, event count, and decision in the certificate match the
  artifact and database.

It accepts only two gate decisions: `AWAIT_APPROVAL` and `REJECT`.
An `AWAIT_APPROVAL` certificate must have passing checks for G1-G6 and G8,
with G7 pending. A `REJECT` certificate must have a failed or unverified check.
A `PROMOTE` decision is rejected because the gate never approves a patch.

Any change to the artifact, patch text, or incident database makes
verification fail.

## Verify offline

```bash
# From the repository root
PYTHONPATH=. .venv/bin/python scripts/verify_gate.py path/to/gate_certificate.json

# If Firebreak is installed
firebreak-verify-gate path/to/gate_certificate.json
```

Exit code `0` means every check passed. Exit code `1` prints a JSON object with
`"ok": false` and the failed check.

## Use in GitHub Actions

```yaml
- name: Firebreak Patch Gate
  id: gate
  uses: 23092-ctrl/firebreak@main
  with:
    spec-path: firebreak-spec.json
    out-dir: firebreak-patch-gate
    isolation: docker

- name: Verify the Gate Certificate offline
  run: firebreak-verify-gate "${{ steps.gate.outputs.certificate }}"
```

The action also exposes `certificate` and `certificate_sha256` outputs.
The CI self-test in this repository runs the verifier on the fixture
certificate and then confirms that a tampered copy fails.

## What it does not prove

- It does not rerun candidate tests. It proves that the preserved test proof,
  gate checks, patch digests, and event chain are internally consistent.
- It does not prove the Docker daemon or host was trusted. Docker isolation is
  the boundary recorded in the artifact, not a kernel-level multi-tenant
  sandbox.
- It does not approve, promote, or merge a patch. `AWAIT_APPROVAL` remains a
  human decision. A human approval is a separate object bound to the candidate
  hashes by `firebreak.patch_gate.validate_approval`.
- It does not call a model or trust a model's claim. Model output is an input
  to the gate, not proof.
- The certificate digest is not a digital signature. It detects accidental or
  unauthorized edits to the evidence bundle; it does not prove who created the
  bundle. Publish the `certificate_sha256` output in CI logs or a signed
  release record if you need an external trust anchor.
