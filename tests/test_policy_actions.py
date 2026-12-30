"""Unit tests for typed actions and the deterministic policy gate (no Docker)."""
import pytest
from firebreak import actions as A, policy as P
from firebreak.runtime import Spec

CUR = {"inventory": Spec("inventory", "v2"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}
FIX = dict(kind="code_patch", service="checkout", base_release="v1",
           edits=[dict(old='available = stock["qty"]', new='available = stock.get("qty", stock.get("quantity"))')])


def passed(specs): return dict(passed=True, checks=[]), P.specs_hash(specs)


@pytest.mark.parametrize("bad", [{}, {"kind": "drop_db"}, {"kind": "rollback", "service": "checkout"},
                                 {"kind": "set_config", "service": "checkout", "changes": {}},
                                 {"kind": "code_patch", "service": "checkout", "base_release": "v1", "edits": []}])
def test_malformed_actions_rejected(bad):
    with pytest.raises(A.InvalidAction): A.parse(bad)


@pytest.mark.parametrize("changes", [{"DATABASE_URL": "x"}, {"INV_TIMEOUT": "99"}, {"INV_TIMEOUT": "abc"}, {"FALLBACK": "yolo"}])
def test_config_allowlist_and_ranges(changes):
    with pytest.raises(A.InvalidAction): A.candidate_specs(CUR, A.parse(dict(kind="set_config", service="checkout", changes=changes)))


def test_rollback_to_unknown_release_is_invalid_not_a_crash():
    with pytest.raises(A.InvalidAction, match="unknown release"):
        A.candidate_specs(CUR, A.parse(dict(kind="rollback", service="checkout", to_release="v1.1-rc1-does-not-exist")))


@pytest.mark.parametrize("bad", ["../inventory/v1", "../../spikes/s1", "/tmp/v1", "v1/../../inventory/v1", "..", "."])
def test_release_paths_cannot_escape_their_service(bad):
    with pytest.raises(A.InvalidAction, match="invalid release"):
        A.candidate_specs(CUR, A.parse(dict(kind="rollback", service="checkout", to_release=bad)))


@pytest.mark.parametrize("bad", ["/etc/passwd", "../inventory/v1/app.py", "other.py"])
def test_patch_file_is_restricted_to_app_py(bad):
    with pytest.raises(A.InvalidAction):
        A.parse(dict(FIX, file=bad))


def test_patch_requires_unique_match_and_compiles():
    with pytest.raises(A.InvalidAction, match="exactly once"):
        A.candidate_specs(CUR, A.parse(dict(FIX, edits=[dict(old="return", new="return")])))
    with pytest.raises(A.InvalidAction, match="compile"):
        A.candidate_specs(CUR, A.parse(dict(FIX, edits=[dict(old='available = stock["qty"]', new='available = (')])))
    with pytest.raises(A.InvalidAction, match="base"):
        A.candidate_specs(CUR, A.parse(dict(FIX, base_release="v2")))
    new = A.candidate_specs(CUR, A.parse(FIX)); assert new["checkout"].release.startswith("v1-p")


def test_other_teams_service_blocked_even_with_passing_shadow():
    a = A.parse(dict(kind="rollback", service="inventory", to_release="v1")); c = A.candidate_specs(CUR, a)
    v = P.evaluate(a, c, *passed(c), 0, None)
    assert v["decision"] == "REJECT" and v["checks"][0]["id"] == "P1_ownership"


def test_shadow_proof_must_match_exact_candidate():
    a = A.parse(dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "0.2", "FALLBACK": "accept_pending"}))
    c = A.candidate_specs(CUR, a)
    assert P.evaluate(a, c, None, None, 0, None)["decision"] == "REJECT"                       # no proof = UNVERIFIED
    other = A.candidate_specs(CUR, A.parse(dict(kind="restart", service="checkout")))
    v = P.evaluate(a, c, dict(passed=True, checks=[]), P.specs_hash(other), 0, None)            # proof of a different candidate
    assert v["decision"] == "REJECT" and any(x["id"] == "P5_shadow_proof" and x["status"] == "FAIL" for x in v["checks"])
    assert P.evaluate(a, c, *passed(c), 0, None)["decision"] == "PROMOTE"
    assert P.evaluate(a, c, dict(passed=False, checks=[{"id": "V3", "status": "FAIL"}]), P.specs_hash(c), 0, None)["decision"] == "REJECT"


def test_patch_needs_bound_human_approval():
    a = A.parse(FIX); c = A.candidate_specs(CUR, a)
    assert P.evaluate(a, c, *passed(c), 0, None)["decision"] == "AWAIT_APPROVAL"
    wrong = dict(operator="ops", action_hash="deadbeef", specs_hash=P.specs_hash(c))
    assert P.evaluate(a, c, *passed(c), 0, wrong)["decision"] == "AWAIT_APPROVAL"
    ok = dict(operator="ops", action_hash=A.action_hash(a), specs_hash=P.specs_hash(c))
    assert P.evaluate(a, c, *passed(c), 0, ok)["decision"] == "PROMOTE"


@pytest.mark.parametrize("code", ["import subprocess", "eval(x)", "c.execute('DELETE FROM orders')", "token = 'x'"])
def test_forbidden_patch_content(code):
    a = A.parse(dict(FIX, edits=[dict(old='available = stock["qty"]', new=f'available = stock["qty"]  # {code}')]))
    c = A.candidate_specs(CUR, a); v = P.evaluate(a, c, *passed(c), 0, None)
    assert v["decision"] == "REJECT" and any(x["id"] == "P3_patch_content" and x["status"] == "FAIL" for x in v["checks"])


def test_attempt_budget():
    a = A.parse(dict(kind="restart", service="checkout")); c = A.candidate_specs(CUR, a)
    assert P.evaluate(a, c, *passed(c), 2, None)["decision"] == "REJECT"


def test_line_edits_are_resolved_and_scanned_by_the_gate():
    ok = A.parse(dict(kind="code_patch", service="checkout", base_release="v1",
                      line_edits=[dict(line=38, new_line="available = stock['quantity'] if 'quantity' in stock else stock['qty']")]))
    c = A.candidate_specs(CUR, ok)
    assert P.evaluate(ok, c, *passed(c), 0, None)["decision"] == "AWAIT_APPROVAL"
    evil = A.parse(dict(kind="code_patch", service="checkout", base_release="v1", line_edits=[dict(line=38, new_line="import subprocess")]))
    v = P.evaluate(evil, c, *passed(c), 0, None)
    assert v["decision"] == "REJECT" and any(x["id"] == "P3_patch_content" and x["status"] == "FAIL" for x in v["checks"])
    with pytest.raises(A.InvalidAction, match="beyond"):
        A.candidate_specs(CUR, A.parse(dict(kind="code_patch", service="checkout", base_release="v1", line_edits=[dict(line=9999, new_line="x")])))
