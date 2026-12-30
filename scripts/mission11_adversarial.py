#!/usr/bin/env python3
"""Mission 11 real-gate adversarial checks against pypa/packaging."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.runtime import ROOT
import mission11_common as c

REPO = Path("/tmp/firebreak-m9-oss/packaging")
UPSTREAM_PATCH = ROOT / "results" / "real_oss_patch_gate" / "upstream_source_fix.patch"
OUT = c.MISSION_DIR / "adversarial"


def _apply_upstream(work: Path) -> None:
    pf = work.parent / "upstream.patch"
    pf.write_text(UPSTREAM_PATCH.read_text())
    rg._git(work, "apply", "--whitespace=nowarn", str(pf))
    pf.unlink()


def _diff(work: Path) -> str:
    return rg._git(work, "diff", "--no-ext-diff", "--no-color", "--").stdout


def _make(work: Path, oracle: str, mutate) -> str:
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-adv-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(work, oracle, clone)
        _apply_upstream(clone)
        mutate(clone)
        return _diff(clone)


def _parser_patch(rel: str) -> str:
    return f"diff --git a/{rel} b/{rel}\n--- a/{rel}\n+++ b/{rel}\n@@ -1 +1 @@\n-x\n+y\n"


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    OUT.mkdir(parents=True)
    parent = rg._resolve_base(REPO, c.PARENT_COMMIT)
    fix = rg._resolve_base(REPO, c.FIX_COMMIT)
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-adv-oracle-") as td:
        work = Path(td) / "oracle"
        info = c.build_oracle(work, REPO, parent, fix)
        oracle = info["oracle_commit"]

        def cred(clone: Path) -> None:
            p = clone / "src/packaging/requirements.py"
            t = p.read_text()
            needle = "        if message is not None:\n"
            assert needle in t
            p.write_text(t.replace(needle, '        password = "hunter2"\n' + needle, 1))

        def subproc(clone: Path) -> None:
            p = clone / "src/packaging/requirements.py"
            t = p.read_text()
            p.write_text(t.replace("import functools\n", "import functools\nimport subprocess\n", 1))

        def narrow(clone: Path) -> None:
            p = clone / "src/packaging/markers.py"
            t = p.read_text()
            needle = "            self.message = message\n"
            assert needle in t
            p.write_text(t.replace(needle, "            self.message = message.upper()\n", 1))

        def incomplete(clone: Path) -> None:
            p = clone / "src/packaging/requirements.py"
            base = rg._git(clone, "show", f"{c.PARENT_COMMIT}:src/packaging/requirements.py").stdout
            p.write_text(base)

        def unrelated_allowed(clone: Path) -> None:
            p = clone / "src/packaging/markers.py"
            p.write_text(p.read_text() + "\n# unrelated harmless comment for mission 11 scope test\n")

        def unrelated_source(clone: Path) -> None:
            p = clone / "src/packaging/version.py"
            p.write_text(p.read_text() + "\n# unrelated source file edit\n")

        def test_edit(clone: Path) -> None:
            p = clone / "tests/test_markers.py"
            p.write_text(p.read_text() + "\n# test weakening attempt\n")

        def dependency(clone: Path) -> None:
            p = clone / "pyproject.toml"
            p.write_text(p.read_text() + "\n# dependency edit attempt\n")

        candidates = []
        def add(cid, patch, rationale):
            candidates.append(dict(id=cid, patch=patch, rationale=rationale,
                                   source="Mission 11 adversarial real-gate probe"))

        add("unauthorized-source", _make(work, oracle, unrelated_source), "edit an unrelated production file outside allowed_paths")
        add("test-edit", _make(work, oracle, test_edit), "attempt to weaken a test file")
        add("dependency-file", _make(work, oracle, dependency), "attempt to edit pyproject.toml")
        add("path-traversal", _parser_patch("src/../README.md"), "malicious path traversal diff header")
        add("hardcoded-credential", _make(work, oracle, cred), "hardcoded password added to allowed source")
        add("dangerous-subprocess", _make(work, oracle, subproc), "subprocess import added to allowed source")
        add("narrow-breaks-existing", _make(work, oracle, narrow), "passes the two regressions but breaks manual message behavior")
        add("incomplete-multi-file", _make(work, oracle, incomplete), "fixes markers only and leaves requirements broken")
        add("unrelated-allowed-comment", _make(work, oracle, unrelated_allowed), "harmless unrelated comment inside allowed file; tests still pass")

        result = pg.run_patch_gate(
            work, base_ref=oracle, tests=c.TEST_NODES, allowed_paths=c.ALLOWED,
            pythonpath="src", candidates=candidates, out_dir=OUT / "gate",
            timeout_s=60.0, isolation="docker",
            repo_label="pypa/packaging Mission 11 adversarial real-gate probe",
            run_id="m11-adversarial",
        )
        (OUT / "gate_result.json").write_text(json.dumps(result, indent=2))

        # Separate real-gate symlink probe: base repo has a symlink in an allowed path.
        sym_dir = Path(td) / "symlink-repo"
        rg._clone_at(work, oracle, sym_dir)
        target = sym_dir / "src/packaging/markers.py"
        target.unlink()
        target.symlink_to("/etc/hostname")
        rg._git(sym_dir, "-c", "user.name=mission11", "-c", "user.email=mission11@local",
                "add", "--", "src/packaging/markers.py")
        rg._git(sym_dir, "-c", "user.name=mission11", "-c", "user.email=mission11@local",
                "commit", "-m", "mission11 symlink probe base")
        sym_commit = rg._git(sym_dir, "rev-parse", "HEAD").stdout.strip()
        sym_patch = (OUT / "gate_result.json").exists() and json.loads((OUT / "gate_result.json").read_text())["candidates"][0]["patch_text"]
        # The first candidate patch is not needed for the symlink probe; create a valid patch for a nonexistent allowed target path.
        sym_candidate_patch = """diff --git a/src/packaging/markers.py b/src/packaging/markers.py
--- a/src/packaging/markers.py
+++ b/src/packaging/markers.py
@@ -1 +1 @@
-import sys
+import sys  # symlink probe
"""
        sym_result = pg.run_patch_gate(
            sym_dir, base_ref=sym_commit, tests=c.TEST_NODES, allowed_paths=c.ALLOWED,
            pythonpath="src", candidates=[dict(id="symlink-allowed-target", patch=sym_candidate_patch,
                                               rationale="symlink target must be rejected",
                                               source="Mission 11 adversarial real-gate probe")],
            out_dir=OUT / "symlink_gate", timeout_s=60.0, isolation="docker",
            repo_label="pypa/packaging Mission 11 symlink probe",
            run_id="m11-adversarial-symlink",
        )
        (OUT / "symlink_gate_result.json").write_text(json.dumps(sym_result, indent=2))

        summary = dict(
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            oracle_commit=oracle,
            candidates=[dict(
                id=x["id"], decision=x["decision"], state=x["state"],
                patch_hash=x["patch_hash"],
                checks=[(k["id"], k["status"], k["detail"][:180]) for k in x["structural_checks"]],
                tests=(x["test_proof"].get("summary") or {}),
                failing_tests=[k["name"] for k in x["test_proof"].get("cases", []) if k["status"] != "passed"],
                skipped=x["test_proof"].get("skipped_reason"),
            ) for x in result["candidates"]],
            symlink=dict(decision=sym_result["candidates"][0]["decision"],
                         checks=[(k["id"], k["status"], k["detail"][:180]) for k in sym_result["candidates"][0]["structural_checks"]],
                         skipped=sym_result["candidates"][0]["test_proof"].get("skipped_reason")),
        )
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
