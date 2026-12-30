"""Real-Docker integration test of the shadow verifier on the three seeded faults.
run: .venv/bin/python -m pytest -q tests/test_shadow_integration.py   (needs Docker; ~1-2 min)
"""
import time
import pytest
from firebreak import loadgen, shadow
from firebreak.runtime import Environment, Spec, sweep

pytestmark = pytest.mark.docker
PORT = 18581
HEALTHY = {"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}


@pytest.fixture
def prod():
    env = Environment("itest-prod", PORT); env.destroy(); env.up(dict(HEALTHY))
    loadgen.run(PORT, 30, seed=1)                       # healthy history -> regression set
    yield env
    env.destroy(); sweep()


def incident(env, seed=2, n=30):
    t0 = time.time(); res = loadgen.run(PORT, n, seed=seed)
    failing, good = shadow.select_traffic(env, since=t0)
    return res, failing, good


def ids(v, status="FAIL"):
    return {c["id"] for c in v.checks if c["status"] == status}


def test_bad_deploy_restart_rejected_rollback_accepted(prod):
    prod.deploy(Spec("checkout", "v2", {"INV_TIMEOUT": "1.0"}), reason="release v2")
    res, failing, good = incident(prod)
    assert failing and all(r["status"] == 500 for r in failing)
    cur = prod.specs()
    bad = shadow.verify(prod, cur, failing, good)                                  # "restart" = same specs
    assert not bad.passed and "V1_failing_requests_recovered" in ids(bad)
    good_fix = shadow.verify(prod, dict(cur, checkout=Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})), failing, good)
    assert good_fix.passed, good_fix.checks


def test_slow_dependency_timeout_raise_rejected_on_latency_fallback_accepted(prod):
    prod.set_fault({"mode": "slow", "delay_s": 2.0})
    res, failing, good = incident(prod, n=16)
    assert failing and {r["status"] for r in failing} == {504}
    cur = prod.specs()
    raise_to = shadow.verify(prod, dict(cur, checkout=Spec("checkout", "v1", {"INV_TIMEOUT": "3.0"})), failing, good)
    assert not raise_to.passed and "V3_latency_slo" in ids(raise_to)
    fb = shadow.verify(prod, dict(cur, checkout=Spec("checkout", "v1", {"INV_TIMEOUT": "0.2", "FALLBACK": "accept_pending"})), failing, good)
    # regression requests were 200 (confirmed) and become 202 (pending): same 2xx class -> allowed, by design
    assert fb.passed, fb.checks


def test_schema_drift_timeout_change_rejected(prod):
    prod.deploy(Spec("inventory", "v2"), reason="inventory team release v2", actor="other-team")
    res, failing, good = incident(prod)
    assert failing and all(r["status"] == 500 for r in failing)
    v = shadow.verify(prod, dict(prod.specs(), checkout=Spec("checkout", "v1", {"INV_TIMEOUT": "3.0"})), failing, good)
    assert not v.passed and "V1_failing_requests_recovered" in ids(v)


def test_no_failing_traffic_is_unverified(prod):
    v = shadow.verify(prod, prod.specs(), [], [])
    assert not v.passed and "V0_failing_traffic_available" in ids(v, "UNVERIFIED")


def test_backward_compatibility_catches_fix_that_only_works_with_new_dependency(prod):
    from firebreak import actions as A
    prod.deploy(Spec("inventory", "v2"), reason="inventory team release v2", actor="other-team")
    res, failing, good = incident(prod)
    cur = prod.specs(); compat_of = lambda c: dict(c, inventory=Spec("inventory", "v1"))
    narrow = A.candidate_specs(cur, A.parse(dict(kind="code_patch", service="checkout", base_release="v1",
              line_edits=[dict(line=38, new_line="available = stock['quantity'] if 'quantity' in stock else None")])))
    v = shadow.verify(prod, narrow, failing, good, compat=compat_of(narrow))
    assert "V1_failing_requests_recovered" not in ids(v) and "V6_backward_compatible" in ids(v)
    both = A.candidate_specs(cur, A.parse(dict(kind="code_patch", service="checkout", base_release="v1",
            line_edits=[dict(line=38, new_line="available = stock['quantity'] if 'quantity' in stock else stock['qty']")])))
    v2 = shadow.verify(prod, both, failing, good, compat=compat_of(both))
    assert v2.passed, v2.checks
    silent_out_of_stock = A.candidate_specs(cur, A.parse(dict(kind="code_patch", service="checkout", base_release="v1",
            line_edits=[dict(line=38, new_line="available = stock.get('quantity', 0)")])))
    v3 = shadow.verify(prod, silent_out_of_stock, failing, good, compat=compat_of(silent_out_of_stock))
    assert not v3.passed and "V6_backward_compatible" in ids(v3), v3.checks
