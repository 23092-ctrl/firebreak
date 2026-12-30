"""Unit tests for the same-candidate comparator (no Docker)."""
from firebreak import actions as A, compare


def test_preserved_candidate_is_exact_run4_proposal():
    c = compare.load_preserved_candidate(100)
    assert c["source"] == "preserved-run4" and c["live"] is False
    assert c["action_hash"] == "d37bf8795e8b"
    assert c["action"]["kind"] == "code_patch"
    assert c["action"]["line_edits"] == [{"line": 38, "new_line": "available = stock.get('quantity', 0)"}]
    assert c["source_incident"] == "INC-20261224-025123-4118"
    assert any(h.category == "dependency_contract_change" for h in c["diagnosis"].hypotheses)


def test_fixed_candidate_agent_proposes_once():
    c = compare.load_preserved_candidate(100)
    a = compare.FixedCandidateAgent(c["diagnosis"], c["action"], c["rationale"])
    assert a.propose(None, None).action == c["action"]
    assert a.propose(None, None) is None


def test_response_summary_counts_success_and_status():
    class R:
        def __init__(self, status): self.status = status
    s = compare.response_summary([R(200), R(200), R(409), R(500)])
    assert s == {"n": 4, "ok": 2, "success_rate": 0.5, "status_counts": {"200": 2, "409": 1, "500": 1}}
