#!/usr/bin/env bash
# Verify the preserved Firebreak Gate Bundle from outside the Firebreak repo.
# Needs only bash, curl (unless local files are supplied), tar, sha256sum, and
# Python 3 standard library. No Firebreak install, portal, model, or API key.
set -euo pipefail

BUNDLE_URL="${FIREBREAK_BUNDLE_URL:-https://raw.githubusercontent.com/23092-ctrl/firebreak/main/results/gate_bundle_evidence/firebreak-gate-bundle.tar.gz}"
BASE_URL="${FIREBREAK_BASE_URL:-https://raw.githubusercontent.com/23092-ctrl/firebreak/main/results/gate_bundle_evidence/base/math_utils.py}"
EXPECTED_SHA256="${FIREBREAK_BUNDLE_SHA256:-9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf}"

if [ "${1:-}" ]; then
  WORKDIR="$1"
  mkdir -p "$WORKDIR"
else
  WORKDIR="$(mktemp -d)"
  trap 'rm -rf "$WORKDIR"' EXIT
fi
cd "$WORKDIR"
rm -rf base verifier result.json tamper_*

if [ "${FIREBREAK_LOCAL_BUNDLE:-}" ]; then
  cp "$FIREBREAK_LOCAL_BUNDLE" firebreak-gate-bundle.tar.gz
else
  curl -fsSL -o firebreak-gate-bundle.tar.gz "$BUNDLE_URL"
fi
mkdir -p base
if [ "${FIREBREAK_LOCAL_BASE:-}" ]; then
  cp "$FIREBREAK_LOCAL_BASE" base/math_utils.py
else
  curl -fsSL -o base/math_utils.py "$BASE_URL"
fi

echo "$EXPECTED_SHA256  firebreak-gate-bundle.tar.gz" | sha256sum -c -

mkdir -p verifier
tar -xzf firebreak-gate-bundle.tar.gz -C verifier

echo "--- clean-room standalone verification (Python stdlib only) ---"
env -i PATH="$PATH" HOME="$WORKDIR" python3 -I -S verifier/verify_gate.py \
  firebreak-gate-bundle.tar.gz --base-dir base > result.json
python3 - <<'PY'
import json
d = json.load(open("result.json"))
c = d["candidates"][0]
assert d["ok"] is True and d["replay_checked"] is True, d
assert d["bundle"]["files_verified"] == 4, d["bundle"]
assert c["approved"] is False and c["decision"] == "AWAIT_APPROVAL", c
print(json.dumps({
    "ok": d["ok"], "replay_checked": d["replay_checked"],
    "files_verified": d["bundle"]["files_verified"],
    "archive_sha256": d["bundle"]["archive_sha256"],
    "decision": c["decision"], "approved": c["approved"],
}, indent=2))
PY

tamper() {
  local name="$1" target="$2"
  set +e
  env -i PATH="$PATH" HOME="$WORKDIR" python3 -I -S verifier/verify_gate.py \
    "$target" --base-dir base > "tamper_${name}.json" 2>&1
  local rc=$?
  set -e
  if [ "$rc" -eq 0 ]; then
    echo "FAIL: tampered $name unexpectedly verified" >&2
    exit 1
  fi
  grep -q '"ok": false' "tamper_${name}.json"
  echo "PASS: tampered $name rejected (exit $rc)"
}

# Certificate tamper: change the certificate bytes in an extracted copy.
cp -a verifier tamper_cert
printf '\n' >> tamper_cert/gate_certificate.json
tamper certificate tamper_cert

# Manifest tamper: change an expected digest in the manifest.
cp -a verifier tamper_manifest
python3 - <<'PY'
import json, pathlib
p = pathlib.Path("tamper_manifest/bundle_manifest.json")
d = json.loads(p.read_text())
d["files"][0]["sha256"] = "0" * 64
p.write_text(json.dumps(d, indent=2))
PY
tamper manifest tamper_manifest

# Patch/evidence tamper: change the artifact decision in an extracted copy.
cp -a verifier tamper_patch
python3 - <<'PY'
import json, pathlib
for p in pathlib.Path("tamper_patch").glob("patch-gate-*.json"):
    d = json.loads(p.read_text())
    d["decision"] = "PROMOTE"
    p.write_text(json.dumps(d, indent=2))
PY
tamper patch tamper_patch

# Incident database tamper: append bytes to the preserved database member.
cp -a verifier tamper_database
db="$(find tamper_database/incidents -type f -name '*.db' | head -1)"
printf '\nTAMPER\n' >> "$db"
tamper database tamper_database

# Archive tamper: corrupt compressed bytes inside the archive itself.
cp firebreak-gate-bundle.tar.gz tamper_archive.tar.gz
python3 - <<'PY'
from pathlib import Path
p = Path("tamper_archive.tar.gz")
data = bytearray(p.read_bytes())
offset = len(data) // 2
data[offset] ^= 0xFF
p.write_bytes(data)
PY
tamper archive tamper_archive.tar.gz

echo "ALL CHECKS PASSED: clean verification, offline replay, and five tamper rejections."
