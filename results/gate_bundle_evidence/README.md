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

## Public download and verification (after release)

Once the Gate Bundle candidate is on `main`, download the preserved sample bundle and base file from GitHub:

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

The same preserved sample is exported to the static judge mirror at `https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/gate-bundle/firebreak-gate-bundle.tar.gz` after release. Expected result: `ok=true`, `replay_checked=true`, and `files_verified=4`. The verifier uses Python standard library only. No Firebreak install, portal, model, or API key is needed.
