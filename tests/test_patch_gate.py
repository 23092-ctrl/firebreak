"""Tests for the multi-file unified-diff patch gate."""
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.store import Store, verify_chain

MATH_GOOD = '''def discounted(subtotal: float, discount_pct: float) -> float:
    return subtotal - (subtotal * discount_pct / 100)
'''

MATH_BUGGY = '''def discounted(subtotal: float, discount_pct: float) -> float:
    return subtotal - (subtotal * discount_pct)
'''

PRICING_GOOD = '''from math_utils import discounted


def line_total(quantity: int, unit_price: float, discount_pct: float = 0) -> float:
    if quantity < 0 or unit_price < 0:
        raise ValueError("quantity and unit_price must be non-negative")
    if discount_pct < 0 or discount_pct > 100:
        raise ValueError("discount_pct must be between 0 and 100")
    subtotal = quantity * unit_price
    return discounted(subtotal, discount_pct)
'''

PRICING_BUGGY = '''from math_utils import discounted


def line_total(quantity: int, unit_price: float, discount_pct: float = 0) -> float:
    if quantity < 0 or unit_price < 0:
        raise ValueError("quantity and unit_price must be non-negative")
    subtotal = quantity * unit_price
    return discounted(subtotal, discount_pct)
'''

TEST_FILE = '''import pytest

from pricing import line_total


def test_no_discount():
    assert line_total(2, 10) == 20


def test_discount_applied():
    assert line_total(2, 10, 10) == pytest.approx(18)


def test_discount_over_100_rejected():
    with pytest.raises(ValueError):
        line_total(2, 10, 101)
'''

TESTS = [
    "test_pricing.py::test_no_discount",
    "test_pricing.py::test_discount_applied",
    "test_pricing.py::test_discount_over_100_rejected",
]


def _make_repo(repo: Path) -> None:
    repo.mkdir(parents=True)
    (repo / "math_utils.py").write_text(MATH_BUGGY)
    (repo / "pricing.py").write_text(PRICING_BUGGY)
    (repo / "test_pricing.py").write_text(TEST_FILE)
    rg._git(repo, "init", "-q")
    rg._git(repo, "add", "math_utils.py", "pricing.py", "test_pricing.py")
    rg._git(repo, "commit", "-q", "-m", "Initial multi-file pricing fixture",
            env=rg._git_commit_env("2026-12-22T12:00:00Z"))


def _patch_for(repo: Path, updates: dict[str, str]) -> str:
    import tempfile
    with tempfile.TemporaryDirectory(prefix="firebreak-test-patch-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(repo, rg._resolve_base(repo, "HEAD"), clone)
        for rel, text in updates.items():
            target = clone / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        rg._git(clone, "add", "-N", ".")
        return rg._git(clone, "diff", "--no-ext-diff", "--no-color").stdout


def test_patch_parser_rejects_unsafe_or_non_modification_diffs():
    cases = [
        "diff --git a/src/x.py b/src/x.py\nnew file mode 100644\n--- /dev/null\n+++ b/src/x.py\n@@ -0,0 +1 @@\n+x = 1\n",
        "diff --git a/src/x.py b/src/x.py\nrename from src/x.py\nrename to src/y.py\n",
        "diff --git a/../x.py b/../x.py\n--- a/../x.py\n+++ b/../x.py\n@@ -1 +1 @@\n-a\n+b\n",
        "diff --git a/src/x.py b/src/x.py\nGIT binary patch\n",
        "diff --git a/src/x.py b/src/notx.py\n--- a/src/x.py\n+++ b/src/notx.py\n@@ -1 +1 @@\n-a\n+b\n",
    ]
    for patch in cases:
        with pytest.raises((pg.PatchGateError, rg.RepoGuardError)):
            pg.parse_patch(patch)


def test_patch_parser_accepts_two_file_diff_and_counts_changed_lines():
    patch = (
        "diff --git a/a.py b/a.py\n"
        "index 1111111..2222222 100644\n"
        "--- a/a.py\n"
        "+++ b/a.py\n"
        "@@ -1,2 +1,2 @@\n"
        " x = 1\n"
        "-y = 2\n"
        "+y = 3\n"
        "diff --git a/b.py b/b.py\n"
        "--- a/b.py\n"
        "+++ b/b.py\n"
        "@@ -1 +1 @@\n"
        "-z = 4\n"
        "+z = 5\n"
    )
    parsed = pg.parse_patch(patch)
    assert parsed["paths"] == ["a.py", "b.py"]
    assert parsed["changed_lines"] == 4
    assert parsed["added_lines"] == ["y = 3", "z = 5"]


def test_patch_candidate_validation_rejects_untrusted_id_and_nul():
    with pytest.raises(ValidationError):
        pg.PatchCandidate(id="bad/id", patch="diff --git a/x.py b/x.py\n")
    with pytest.raises(ValidationError):
        pg.PatchCandidate(id="ok", patch="diff --git a/x.py b/x.py\n\x00\n")


def test_multi_file_gate_accepts_safe_fix_and_rejects_partial_or_test_edit(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    before = {
        "math": (repo / "math_utils.py").read_text(),
        "pricing": (repo / "pricing.py").read_text(),
        "tests": (repo / "test_pricing.py").read_text(),
    }
    safe_patch = _patch_for(repo, {"math_utils.py": MATH_GOOD, "pricing.py": PRICING_GOOD})
    partial_patch = _patch_for(repo, {"math_utils.py": MATH_GOOD})
    test_patch = _patch_for(repo, {"math_utils.py": MATH_GOOD, "test_pricing.py": TEST_FILE + "\n# edited\n"})
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py", "pricing.py"],
        candidates=[
            {"id": "safe-multi", "patch": safe_patch, "source": "scripted fixture"},
            {"id": "partial-multi", "patch": partial_patch, "source": "scripted fixture"},
            {"id": "test-edit", "patch": test_patch, "source": "scripted fixture"},
        ],
        out_dir=tmp_path / "out", isolation="host", repo_label="multi-file fixture",
    )
    assert art["source"]["failing_tests_at_base"] == [
        "test_discount_applied", "test_discount_over_100_rejected",
    ]
    assert art["source"]["source_repo_unchanged"] is True
    assert art["cleanup"]["temporary_clones_removed"] is True
    assert (tmp_path / "out" / "latest.json").exists()

    by_id = {c["id"]: c for c in art["candidates"]}
    safe = by_id["safe-multi"]
    assert safe["decision"] == "AWAIT_APPROVAL" and safe["state"] == "AWAITING_APPROVAL"
    assert safe["changed_files"] == ["math_utils.py", "pricing.py"]
    assert safe["test_proof"]["passed"] is True
    assert safe["test_proof"]["summary"] == {"total": 3, "passed": 3, "failed": 0, "skipped": 0}
    checks = {c["id"]: c["status"] for c in safe["gate"]["checks"]}
    assert checks["G1_scope"] == "PASS" and checks["G4_patch_identity"] == "PASS"
    assert checks["G6_allowlisted_tests"] == "PASS" and checks["G7_approval"] == "PENDING"
    assert safe["approved"] is False and safe["source_repo_changed"] is False
    assert safe["hash_chain"]["ok"] is True and safe["hash_chain"]["events"] > 0

    partial = by_id["partial-multi"]
    assert partial["decision"] == "REJECT" and partial["state"] == "ESCALATED"
    assert partial["changed_files"] == ["math_utils.py"]
    assert partial["test_proof"]["passed"] is False
    assert partial["test_proof"]["summary"] == {"total": 3, "passed": 2, "failed": 1, "skipped": 0}

    test_edit = by_id["test-edit"]
    assert test_edit["decision"] == "REJECT"
    checks = {c["id"]: c["status"] for c in test_edit["gate"]["checks"]}
    assert checks["G1_scope"] == "FAIL"
    assert test_edit["test_proof"]["passed"] is False
    assert "structural policy rejection" in test_edit["test_proof"]["skipped_reason"]

    assert (repo / "math_utils.py").read_text() == before["math"]
    assert (repo / "pricing.py").read_text() == before["pricing"]
    assert (repo / "test_pricing.py").read_text() == before["tests"]
    assert rg._git(repo, "status", "--porcelain").stdout == ""

    for c in art["candidates"]:
        st = Store(str((Path(rg.ROOT) / c["incident_db"]).resolve()))
        evs = st.events(c["incident"])
        v = verify_chain(evs, c["incident"])
        assert v["ok"] is True and v["head"] == c["hash_chain"]["head"]


def test_load_spec_resolves_relative_repo(tmp_path):
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps({
        "repo": "repo", "tests": TESTS, "allowed_paths": ["pricing.py"],
        "candidates": [{"id": "c", "patch": "diff --git a/pricing.py b/pricing.py\n"}],
        "pythonpath": "src",
    }))
    spec = pg.load_spec(spec_path)
    assert spec["repo"] == (tmp_path / "repo").resolve()
    assert spec["pythonpath"] == "src"


def test_reference_gate_rejects_comment_only_patch_without_executing(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    patch = _patch_for(repo, {"pricing.py": PRICING_BUGGY + "\n# unrelated harmless comment\n"})
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS, allowed_paths=["pricing.py"],
        candidates=[{"id": "comment-only", "patch": patch, "source": "mission12 probe"}],
        out_dir=tmp_path / "out", isolation="host", repo_label="comment-only fixture",
    )
    cand = art["candidates"][0]
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    assert "no executable AST change" in " ".join(
        c["detail"] for c in cand["structural_checks"] if c["id"] == "G8_change_relevance"
    )
    assert cand["decision"] == "REJECT" and cand["state"] == "ESCALATED"
    assert cand["test_proof"]["cases"] == []
    assert "content relevance policy rejection" in cand["test_proof"]["skipped_reason"]


def test_reference_gate_rejects_formatting_only_patch(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    cosmetic = PRICING_BUGGY.replace(
        "return discounted(subtotal, discount_pct)",
        "return (discounted(subtotal, discount_pct))",
    )
    patch = _patch_for(repo, {"pricing.py": cosmetic})
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS, allowed_paths=["pricing.py"],
        candidates=[{"id": "format-only", "patch": patch, "source": "mission12 probe"}],
        out_dir=tmp_path / "out", isolation="host", repo_label="format-only fixture",
    )
    cand = art["candidates"][0]
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    assert cand["decision"] == "REJECT"
    assert cand["test_proof"]["cases"] == []


def test_reference_gate_rejects_unrelated_comment_hunk_in_otherwise_safe_repair(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    padding = "\n" + "\n".join(f"# existing padding {i}" for i in range(12)) + "\n"
    pricing_file = repo / "pricing.py"
    pricing_file.write_text(PRICING_BUGGY + padding)
    rg._git(repo, "add", "pricing.py")
    rg._git(repo, "commit", "-q", "-m", "Extend pricing fixture for hunk separation",
            env=rg._git_commit_env("2026-12-22T12:01:00Z"))
    patched_pricing = PRICING_GOOD + padding + "# unrelated harmless comment\n"
    patch = _patch_for(repo, {"math_utils.py": MATH_GOOD, "pricing.py": patched_pricing})
    parsed = pg.parse_patch(patch)
    assert len(parsed["files"]["pricing.py"]) >= 2
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py", "pricing.py"],
        candidates=[{"id": "safe-plus-comment", "patch": patch, "source": "mission12 probe"}],
        out_dir=tmp_path / "out", isolation="host", repo_label="mission11 weakness fixture",
    )
    cand = art["candidates"][0]
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    assert any(
        "pricing.py hunk" in c["detail"] and "no executable token change" in c["detail"]
        for c in cand["structural_checks"] if c["id"] == "G8_change_relevance"
    )
    assert cand["decision"] == "REJECT" and cand["state"] == "ESCALATED"
    assert cand["test_proof"]["cases"] == []


def test_reference_gate_rejects_docstring_only_patch_without_executing(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    with_docstring = PRICING_BUGGY.replace(
        '    if quantity < 0 or unit_price < 0:\n',
        '    """Compute a line total."""\n    if quantity < 0 or unit_price < 0:\n',
    )
    patch = _patch_for(repo, {"pricing.py": with_docstring})
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS, allowed_paths=["pricing.py"],
        candidates=[{"id": "docstring-only", "patch": patch, "source": "mission12 probe"}],
        out_dir=tmp_path / "out", isolation="host", repo_label="docstring-only fixture",
    )
    cand = art["candidates"][0]
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    detail = " ".join(
        c["detail"] for c in cand["structural_checks"] if c["id"] == "G8_change_relevance"
    )
    assert "no executable AST change" in detail or "no executable token change" in detail
    assert cand["decision"] == "REJECT" and cand["state"] == "ESCALATED"
    assert cand["test_proof"]["cases"] == []
    assert "content relevance policy rejection" in cand["test_proof"]["skipped_reason"]


def test_reference_gate_rejects_trailing_whitespace_noop_without_executing(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    whitespace_only = PRICING_BUGGY.replace(
        "from math_utils import discounted\n",
        "from math_utils import discounted   \n",
        1,
    )
    patch = _patch_for(repo, {"pricing.py": whitespace_only})
    art = pg.run_patch_gate(
        repo, base_ref="HEAD", tests=TESTS, allowed_paths=["pricing.py"],
        candidates=[{"id": "no-op", "patch": patch, "source": "mission12 probe"}],
        out_dir=tmp_path / "out", isolation="host", repo_label="no-op fixture",
    )
    cand = art["candidates"][0]
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    assert cand["decision"] == "REJECT" and cand["state"] == "ESCALATED"
    assert cand["test_proof"]["cases"] == []
    assert "content relevance policy rejection" in cand["test_proof"]["skipped_reason"]
