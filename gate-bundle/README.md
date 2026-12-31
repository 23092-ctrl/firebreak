# Gate Bundle evidence (fixture)

This directory is new local evidence for the portable Gate Bundle and
standalone replay verifier. It does not replace any Mission 1-15 evidence.

## Files

- `firebreak-gate-bundle.tar.gz` — sample bundle from the deterministic
  `scripts/action_fixture.py` fixture and `scripts/action_gate.py
  --isolation host`, produced 2026-12-31. SHA-256:
  `9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf`.
- `base/math_utils.py` — unmodified base file for offline patch replay.
- `clean_room_verify.json` — result from `python3 -I -S` with a clean
  environment, no Firebreak package, no `PYTHONPATH`, and `--base-dir base`.
  Result: `ok=true`, `replay_checked=true`, 4 bundle files verified.
- `docker_verify.json` — same result inside `python:3.14-slim` with
  `--network none`, `--read-only`, UID 65534, a 64 MB `/tmp` tmpfs, and
  `--base-dir /base` mounted read-only. Result: `ok=true`,
  `replay_checked=true`.
- `tamper_verify.json` — result after changing the artifact decision to
  `PROMOTE` in an extracted bundle copy: exit code 1, `"ok": false`, and
  `bundle file digest mismatch`.

## Reproduce

```bash
mkdir -p /tmp/firebreak-evidence
tar -xzf firebreak-gate-bundle.tar.gz -C /tmp/firebreak-evidence
python3 -I -S /tmp/firebreak-evidence/verify_gate.py \
  firebreak-gate-bundle.tar.gz --base-dir base
```

The verifier uses only the Python standard library. With `--base-dir` or
`--repo`, it reapplies the patch offline and recomputes the patched-file
SHA-256 digests. It does not execute candidate code, rerun tests, or provide a
digital signature. `AWAIT_APPROVAL` remains a human decision.

## Public download and verification

Download the preserved sample bundle and base file from public `main` (or use the mirror URL below):

```bash
curl -L -o firebreak-gate-bundle.tar.gz \
  https://raw.githubusercontent.com/23092-ctrl/firebreak/main/results/gate_bundle_evidence/firebreak-gate-bundle.tar.gz
curl -L -o math_utils.py \
  https://raw.githubusercontent.com/23092-ctrl/firebreak/main/results/gate_bundle_evidence/base/math_utils.py
echo "9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf  firebreak-gate-bundle.tar.gz" | sha256sum -c
mkdir -p /tmp/firebreak-evidence/base /tmp/firebreak-verify
tar -xzf firebreak-gate-bundle.tar.gz -C /tmp/firebreak-verify
cp math_utils.py /tmp/firebreak-evidence/base/math_utils.py
python3 -I -S /tmp/firebreak-verify/verify_gate.py firebreak-gate-bundle.tar.gz --base-dir /tmp/firebreak-evidence/base
```

The same preserved sample is exported to the static judge mirror at `https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/gate-bundle/firebreak-gate-bundle.tar.gz` and served by the live Judge Portal at `/gate-bundle/firebreak-gate-bundle.tar.gz`. Expected result: `ok=true`, `replay_checked=true`, and `files_verified=4`, with `decision=AWAIT_APPROVAL` and `approved=false`. The verifier uses Python standard library only. No Firebreak install, portal, model, or API key is needed.

## External consumer in a separate directory

The script `external_consumer/verify_from_outside.sh` runs the complete public consumer workflow from a fresh directory outside the Firebreak repository. It downloads the bundle and base file (or accepts local files), checks SHA-256, extracts the standalone verifier, runs offline replay with `python3 -I -S`, and rejects tampered certificate, manifest, patch/evidence, incident database, and archive copies:

```bash
bash external_consumer/verify_from_outside.sh
```

Expected final line: `ALL CHECKS PASSED: clean verification, offline replay, and five tamper rejections.` For an offline/local run in CI use:

```bash
FIREBREAK_LOCAL_BUNDLE="$PWD/results/gate_bundle_evidence/firebreak-gate-bundle.tar.gz" \
FIREBREAK_LOCAL_BASE="$PWD/results/gate_bundle_evidence/base/math_utils.py" \
  results/gate_bundle_evidence/external_consumer/verify_from_outside.sh
```

## Security boundary

The bundle is **hash-bound, not digitally signed**. Hashes detect changed content relative to the manifest and certificate. Anyone who can replace both the published bundle and its published digest can create a different self-consistent bundle. Integrity verification and offline replay do **not** rerun tests, digitally sign the bundle, or approve a patch; `AWAIT_APPROVAL` remains a human decision. Hosted CI checks this exact preserved artifact's SHA-256, clean-room replay, and tamper rejections before publication.
