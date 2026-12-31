# Firebreak Gate Certificate and Gate Bundle

A Gate Certificate is a portable proof card for one Firebreak Patch Gate run.
A Gate Bundle packages that certificate with the gate artifact, incident
databases, and a standalone verifier into one `.tar.gz` file.

A reviewer or CI job can verify a bundle offline in a clean environment. It
does not need to install Firebreak, call a model, or trust the Judge Portal.
The bundled verifier uses only the Python standard library.

## What it proves

The certificate is written beside the gate artifact as `gate_certificate.json`.
Verification recomputes and checks:

- the SHA-256 digest of the gate result file;
- the tested base commit and the source-repository-unchanged flags;
- each candidate's patch SHA-256 and short patch hash;
- changed-file lists and changed-file digest metadata;
- base-file SHA-256 digests for the files changed by the patch;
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

## Gate Bundle format

The action and `build_certificate` workflow write
`firebreak-gate-bundle.tar.gz` beside the artifact. The bundle contains:

- `gate_certificate.json`;
- the exact Patch Gate artifact JSON;
- each candidate's preserved incident SQLite database under `incidents/`;
- `verify_gate.py`, a standalone copy of the verifier;
- `bundle_manifest.json`, which binds every member path, byte count, and
  SHA-256 digest, plus the certificate and artifact digests.

Bundle creation is deterministic for the same input files: fixed member order,
fixed modes, zero mtimes, and gzip mtime 0. The action exposes `bundle` and
`bundle_sha256` outputs. The bundle digest detects edits inside the bundle. It
is **not** a digital signature and does not prove who created the bundle.

## Offline verification and independent replay

With Firebreak installed:

```bash
firebreak-verify-gate path/to/firebreak-gate-bundle.tar.gz
```

With no Firebreak install, extract the bundle and run its verifier with an
isolated Python process:

```bash
mkdir -p /tmp/fb-bundle
tar -xzf firebreak-gate-bundle.tar.gz -C /tmp/fb-bundle

# Verify the preserved evidence and hash chains.
python3 -I -S /tmp/fb-bundle/verify_gate.py firebreak-gate-bundle.tar.gz

# Also replay the patch against the exact base commit and recompute patched
# file digests. This uses git show and does not execute candidate code.
python3 -I -S /tmp/fb-bundle/verify_gate.py firebreak-gate-bundle.tar.gz \
  --repo /path/to/base-repository

# Or supply unmodified base files without git.
python3 -I -S /tmp/fb-bundle/verify_gate.py firebreak-gate-bundle.tar.gz \
  --base-dir /path/to/base-files
```

Exit code `0` means every check passed. Exit code `1` prints a JSON object with
`"ok": false` and the failed check. The JSON result includes `replay_checked`
and, for each candidate, the replay method and recomputed patched-file digests.

Replay is a pure-Python strict unified-diff application. It checks the base
files against the certificate's `base_file_sha256`, applies the patch without
executing code, and recomputes the patched-file digests. A forged artifact that
changes a patched-file digest and is then re-wrapped in a matching certificate
and bundle still fails when verified with `--repo` or `--base-dir`.

Example results on the local fixture:

- Standalone verifier with `python3 -I -S`, no Firebreak install, no
  `PYTHONPATH`, and a clean environment: `ok: true`, `replay_checked: true`.
- Tampered artifact inside a bundle: `bundle file digest mismatch`.
- Forged patched-file digest with a rebuilt certificate and bundle: fails with
  `recomputed patched digest mismatch`.
- Clean read-only Docker container (`python:3.14-slim`, `--network none`,
  `--read-only`, non-root UID 65534, `--base-dir` mounted read-only):
  `ok: true`, `replay_checked: true`.

## Use in GitHub Actions

```yaml
- name: Firebreak Patch Gate
  id: gate
  uses: 23092-ctrl/firebreak@main
  with:
    spec-path: firebreak-spec.json
    out-dir: firebreak-patch-gate
    isolation: docker

- name: Verify the Gate Bundle offline
  run: |
    firebreak-verify-gate "${{ steps.gate.outputs.bundle }}"
```

The action exposes `certificate`, `certificate_sha256`, `bundle`, and
`bundle_sha256` outputs. The action summary includes the bundle path. The CI
self-test in this repository runs the standalone verifier from the bundle with
`python3 -I -S --repo` and confirms that a tampered bundle copy fails.

## What it does not prove

- It does not rerun candidate tests. It proves that the preserved test proof,
  gate checks, patch digests, base-file digests, incident database, and event
  chain are internally consistent, and that the patch maps the base files to
  the claimed patched digests. Test re-execution is a separate action.
- It does not prove who created the bundle. The certificate and bundle use
  SHA-256 digests, not a digital signature or trusted external timestamp.
- It does not prove the Docker daemon or host was trusted. Docker isolation is
  the boundary recorded in the artifact, not a kernel-level multi-tenant
  sandbox.
- It does not approve, promote, or merge a patch. `AWAIT_APPROVAL` remains a
  human decision. A human approval is a separate object bound to the candidate
  hashes by `firebreak.patch_gate.validate_approval`.
- It does not call a model or trust a model's claim. Model output is an input
  to the gate, not proof.
- Replay requires the exact base commit files through `--repo` or `--base-dir`.
  Without them, the verifier checks the certificate, artifact, manifest,
  incident database, and hash chain but reports `replay_checked: false`.
