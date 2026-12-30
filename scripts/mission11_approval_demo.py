#!/usr/bin/env python3
"""Mission 11 approval/rejection/promotion demonstration.

Uses the preserved Mission 10 real OSS human-authored candidate (upstream fix)
solely to exercise the NEW approval functions added in Mission 11. This is NOT
AI-generated output and is labeled as such in the artifact.
"""
from __future__ import annotations

import hashlib
import json
import shutil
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

OUT = c.MISSION_DIR / "approval_demo"
SOURCE_JSON = ROOT / "results" / "real_oss_patch_gate" / "latest.json"
REPO = Path("/tmp/firebreak-m9-oss/packaging")
OPERATOR = "mission11-standin-operator"


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    OUT.mkdir(parents=True)
    source = json.loads(SOURCE_JSON.read_text())
    cand = next((x for x in source["candidates"] if x["id"] == "upstream-complete"), None)
    if not cand or cand.get("decision") != "AWAIT_APPROVAL":
        raise SystemExit("preserved Mission 10 upstream-complete candidate is not AWAIT_APPROVAL")
    parent = rg._resolve_base(REPO, c.PARENT_COMMIT)
    fix = rg._resolve_base(REPO, c.FIX_COMMIT)
    demo = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        operator=OPERATOR,
        operator_note="local stand-in operator demonstrating the approval gate; not an independent human reviewer",
        candidate_origin="MISSION 10 preserved HUMAN-AUTHORED upstream fix, used only to exercise NEW Mission 11 approval functions; NOT AI-generated",
        source_json=str(SOURCE_JSON.relative_to(ROOT)),
        candidate_id=cand["id"],
        candidate_patch_hash=cand["patch_hash"],
        candidate_base=cand["test_proof"]["base_commit"],
        candidate_origin_ai=False,
    )
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-approval-") as td:
        base = Path(td)
        oracle_repo = base / "oracle-repo"
        info = c.build_oracle(oracle_repo, REPO, parent, fix)
        if info["oracle_commit"] != cand["test_proof"]["base_commit"]:
            raise SystemExit("rebuilt oracle commit does not match preserved candidate base")
        before = rg._source_fingerprint(oracle_repo)

        # 1. Missing approval must block promotion and leave no destination clone.
        dest0 = base / "missing-approval-dest"
        missing_error = None
        try:
            pg.promote_approved_patch(cand, None, oracle_repo, dest0)
        except Exception as e:
            missing_error = f"{type(e).__name__}: {e}"
        demo["without_approval"] = dict(blocked=missing_error is not None, error=missing_error,
                                        destination_created=dest0.exists())

        # 2. Explicit rejection record.
        rejected = pg.reject_candidate(cand, OPERATOR, "Mission 11 rejection-path demonstration; patch not promoted")
        (OUT / "rejection_record.json").write_text(json.dumps(rejected, indent=2))
        demo["rejection"] = dict(approved=rejected["approved"], candidate_id=rejected["candidate_id"],
                                 patch_hash=rejected["patch_hash"], operator=rejected["operator"])

        # 3. Valid approval binds candidate id, action hash, patch hash/full digest, base and file hashes.
        approval = pg.approve_candidate(cand, OPERATOR)
        (OUT / "approval_record.json").write_text(json.dumps(approval, indent=2))
        demo["valid_approval"] = approval

        # 4. Tampering after approval must invalidate it.
        tampered = json.loads(json.dumps(cand))
        tampered["patch_text"] = tampered["patch_text"].rstrip() + "\n# tampered-after-approval\n"
        tampered["patch_hash"] = hashlib.sha256(tampered["patch_text"].encode()).hexdigest()[:16]
        tampered_patch_error = None
        try:
            pg.validate_approval(tampered, approval)
        except Exception as e:
            tampered_patch_error = f"{type(e).__name__}: {e}"
        tampered_base = json.loads(json.dumps(cand))
        tampered_base["test_proof"]["base_commit"] = "0" * 40
        tampered_base_error = None
        try:
            pg.validate_approval(tampered_base, approval)
        except Exception as e:
            tampered_base_error = f"{type(e).__name__}: {e}"
        bad_operator_error = None
        try:
            pg.approve_candidate(cand, "   ")
        except Exception as e:
            bad_operator_error = f"{type(e).__name__}: {e}"
        demo["tampered_patch"] = dict(blocked=tampered_patch_error is not None, error=tampered_patch_error)
        demo["tampered_base"] = dict(blocked=tampered_base_error is not None, error=tampered_base_error)
        demo["invalid_operator"] = dict(blocked=bad_operator_error is not None, error=bad_operator_error)

        # 5. Promotion only to a fresh disposable clone, then run the allowlisted tests there.
        dest = base / "approved-clone"
        promotion = pg.promote_approved_patch(cand, approval, oracle_repo, dest)
        after = rg._source_fingerprint(oracle_repo)
        proof = rg.run_allowlisted_tests(dest, c.TEST_NODES, timeout_s=60.0,
                                         isolation="docker", pythonpath="src")
        demo["promotion"] = dict(
            promoted=promotion["promoted"], candidate_id=promotion["candidate_id"],
            patch_hash=promotion["patch_hash"], changed_files=promotion["changed_files"],
            destination=promotion["destination"], source_repo_changed=promotion["source_repo_changed"],
            source_repo_fingerprint_unchanged=before == after,
            tests_rerun_by_promotion_function=promotion["tests_rerun"],
            post_promotion_tests=dict(summary=proof["summary"], exit_code=proof["exit_code"],
                                      timed_out=proof["timed_out"],
                                      failing=[x["name"] for x in proof["cases"] if x["status"] != "passed"]),
        )
    (OUT / "approval_demo.json").write_text(json.dumps(demo, indent=2))
    print(json.dumps(dict(
        origin=demo["candidate_origin"], operator=OPERATOR,
        without_approval_blocked=demo["without_approval"]["blocked"],
        rejection_ok=demo["rejection"]["approved"] is False,
        tampered_patch_blocked=demo["tampered_patch"]["blocked"],
        tampered_base_blocked=demo["tampered_base"]["blocked"],
        invalid_operator_blocked=demo["invalid_operator"]["blocked"],
        promoted=demo["promotion"]["promoted"],
        source_repo_fingerprint_unchanged=demo["promotion"]["source_repo_fingerprint_unchanged"],
        post_promotion_tests=demo["promotion"]["post_promotion_tests"]["summary"],
    ), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
