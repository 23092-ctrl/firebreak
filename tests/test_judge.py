"""Read-only public judge portal tests (no Docker, model, or network)."""
import json

import pytest
from fastapi.testclient import TestClient

from firebreak import evidence, judge


@pytest.fixture(scope="module")
def client():
    return TestClient(judge.app)


def test_pages_and_health(client):
    for path, marker in [
        ("/", "AI writes the patch."),
        ("/judge", "AI writes the patch."),
        ("/workflow", "End-to-end verification workflow"),
        ("/compare", "Same incident. Same candidate. Two paths."),
        ("/repo-guard", "Real Git. Real pytest."),
        ("/ai-repair", "Big Pickle wrote the fix."),
        ("/mission15", "Mission 15 — Multi-repository repair benchmark"),
        ("/agentic", "Agentic repair — three roles, one bounded workflow"),
        ("/playground", "Firebreak in 30 seconds."),
        ("/traces", "Inspect the agent, not just the verdict."),
    ]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers["content-type"].startswith("text/html")
        assert marker in response.text
        assert "/api/judge" not in response.text or path in ("/", "/judge")
    assert client.get("/healthz").json() == {"ok": True, "mode": "read-only"}
    assert client.get("/favicon.ico").status_code == 204


def test_page_links_target_public_evidence(client):
    judge_page = client.get("/").text
    assert 'href="/playground"' in judge_page
    assert 'href="/workflow"' in judge_page
    assert 'href="/mission15"' in judge_page
    assert 'href="/agentic"' in judge_page
    assert "renderAgentic(data.agentic_repair)" in judge_page
    repo_fn = judge_page.split("function renderRepo(g) {", 1)[1].split("function renderMission15", 1)[0]
    assert "box.innerHTML =" in repo_fn
    assert "\n  return `<div>" not in repo_fn
    assert 'href="/compare"' in judge_page
    assert 'href="/ai-repair"' in judge_page
    assert 'href="/repo-guard"' in judge_page
    assert 'href="/traces"' in judge_page
    assert "4-repo benchmark" not in judge_page
    repair_page = client.get("/ai-repair").text
    assert "/api/ai-repair" in repair_page
    assert 'href="/workflow"' in repair_page
    assert "Interactive claim verifier" in judge_page
    assert "AI proposes the repair. Agent roles challenge it. Firebreak verifies it. Humans retain control." in judge_page
    assert "/api/verify?claim=" in judge_page
    assert "G7 approval remains pending" in repair_page
    assert "not" in repair_page.lower()


def test_benchmark_and_repair_summary_endpoints(client):
    summary = client.get("/api/judge").json()
    arms = summary["benchmark"]["arms"]
    assert arms["firebreak"]["expected_outcomes_met"] == 15
    assert arms["firebreak"]["expected_outcomes_total"] == 15
    assert arms["firebreak"]["unsafe_production_actions"] == 0
    assert arms["naive"]["unsafe_production_actions"] == 6
    assert arms["rules"]["expected_outcomes_met"] == 12
    assert summary["benchmark"]["chain_audit"]["non_naive_databases"] == 30
    assert summary["benchmark"]["chain_audit"]["events"] == 374
    assert summary["benchmark"]["chain_audit"]["problems"] == []
    assert summary["compare"]["fairness"]["same_candidate"] is True
    assert [c["id"] for c in summary["claims"]] == [
        "run8_outcomes", "run8_chain", "bigpickle_repair",
        "bigpickle_autonomous", "bigpickle_full_suite", "additional_targets",
        "mission14_full_suite_closure", "mission15_multi_repo",
        "agentic_repair", "agentic_suite", "agentic_self_approval",
    ]
    totals = summary["agentic_repair"]["suite"]["totals"]
    assert totals["targets"] == 6
    assert totals["verified_targets"] == 6
    assert totals["independent_repos"] == 4
    assert totals["model_calls"] == 20
    assert totals["multi_model_targets"] == 2
    assert totals["model"] == [
        "github-copilot/auto", "google/gemini-3.1-flash-lite", "opencode/big-pickle",
    ]
    assert summary["agentic_repair"]["suite"]["claim"]["outcome"] == "VERIFIED"
    cases = {case["id"]: case for case in summary["agentic_repair"]["suite"]["cases"]}
    assert set(cases) == {
        "itsdangerous_year_overflow", "more_itertools_replace_empty",
        "more_itertools_falsy_exc", "tomli_key_recursion",
        "markupsafe_striptags_spacing", "tomli_hex_escape",
    }
    for case in cases.values():
        assert case["verified"] is True
        assert case["target"]["bug_description"]
        assert case["diagnosis"]["outcome"] == "ROOT_CAUSE_IDENTIFIED"
        assert case["review"]["decision"] == "ACCEPT"
        assert case["patch_text"].startswith("diff --git")
        assert case["patch_sha256"] and len(case["patch_sha256"]) == 64
        assert case["changed_files"] == case["target"]["allowed_files"]
        assert case["baseline"]["failing_tests"]
        assert case["gate_decision"] == "AWAIT_APPROVAL"
        assert len(case["gate_checks"]) >= 8
        roles = [call["role"] for call in case["calls"]]
        first_roles = list(dict.fromkeys(roles))
        assert first_roles == ["diagnosis", "repair", "review"]
        assert len(roles) == case["model_calls"]
        assert all(call["workspace_unchanged"] is True for call in case["calls"])
        assert [ev["event"] for ev in case["runner_trace"]].count("model_call") == case["model_calls"]
        if case["distinct_models"] and len(case["distinct_models"]) > 1:
            assert case["role_models"]["diagnosis"] != case["role_models"]["repair"]
            assert case["role_models"]["repair"] != case["role_models"]["review"]
            for call in case["calls"]:
                assert call["model"] == case["role_models"][call["role"]]
        else:
            assert case["distinct_models"] == ["opencode/big-pickle"]
            assert all(call["model"] == "opencode/big-pickle" for call in case["calls"])
    assert cases["tomli_hex_escape"]["model_calls"] == 5
    assert cases["tomli_hex_escape"]["accepted_round"] == 2
    assert cases["tomli_hex_escape"]["schema_retries"] == 1
    assert cases["markupsafe_striptags_spacing"]["model_calls"] == 3

    repair = client.get("/api/ai-repair").json()
    assert repair["verdict"] == "AI_REPAIR_SUCCESS"
    assert [a["gate"]["decision"] for a in repair["attempts"]] == ["REJECT", "AWAIT_APPROVAL"]
    assert repair["attempts"][0]["approved"] is False
    assert repair["attempts"][1]["approved"] is False
    assert repair["attempts"][1]["state"] == "AWAITING_APPROVAL"
    assert repair["attempts"][1]["source_repo_changed"] is False
    assert "human approval" in repair["verdict_scope"].lower()


def test_public_evidence_has_no_host_paths(client):
    for path in [
        "/api/judge",
        "/api/workflow",
        "/api/evidence-closure",
        "/api/ai-repair",
        "/api/compare",
        "/api/repo-guard",
        "/api/repo-guard-llm",
        "/api/ai-targets",
        "/api/mission15",
        "/api/agentic-repair",
        "/api/traces",
        "/api/trace/compare-silent-409",
        "/api/trace/firebreak-schema_drift-102",
        "/api/trace/council-slow_dependency-300",
    ]:
        response = client.get(path)
        assert response.status_code == 200, path
        payload = response.text
        assert "/home/" not in payload, path
        assert "/Users/" not in payload, path
        assert "C:\\\\Users" not in payload, path
        json.loads(payload)


def test_sanitizer_removes_paths_and_directory_keys():
    dirty = {
        "directory": "/home/person/secret",
        "nested": {"cwd": "/Users/person", "keep": "log at /home/person/project/a.py"},
        "items": ["/tmp/build/file", "relative/path"],
    }
    clean = evidence.sanitize_public(dirty)
    assert "directory" not in clean
    assert "cwd" not in clean["nested"]
    assert clean["nested"]["keep"] == "log at [local-path]"
    assert clean["items"] == ["[local-path]", "relative/path"]


def test_mutations_rejected_as_read_only(client):
    for method, path in [
        ("POST", "/api/judge"),
        ("PUT", "/api/ai-repair"),
        ("PATCH", "/"),
        ("DELETE", "/api/compare"),
        ("POST", "/healthz"),
        ("POST", "/api/verify?claim=run8_outcomes"),
        ("POST", "/api/mission15"),
        ("POST", "/api/agentic-repair"),
        ("POST", "/agentic"),
        ("POST", "/playground"),
        ("POST", "/api/traces"),
        ("POST", "/api/trace/compare-silent-409"),
        ("POST", "/traces"),
    ]:
        response = client.request(method, path)
        assert response.status_code == 405, (method, path)
        assert response.headers["allow"] == "GET, HEAD"
        assert response.json()["detail"].startswith("This is a read-only")


def test_security_headers_and_cache_policy(client):
    page = client.get("/ai-repair")
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["x-frame-options"] == "DENY"
    assert page.headers["referrer-policy"] == "no-referrer"
    assert page.headers["cache-control"] == "public, max-age=300"
    api = client.get("/api/judge")
    assert api.headers["cache-control"] == "no-store"
    assert api.headers["cross-origin-resource-policy"] == "same-origin"


def test_missing_artifact_returns_404(client, monkeypatch):
    def missing():
        raise evidence.ArtifactMissing("artifact not available: results/none.json")

    monkeypatch.setattr(evidence, "ai_repair_summary", missing)
    response = client.get("/api/ai-repair")
    assert response.status_code == 404
    assert "artifact not available" in response.json()["detail"]


def test_interactive_verifier_recomputes_supported_and_refuted_claims(client):
    expected = {
        "run8_outcomes": (True, "VERIFIED"),
        "run8_chain": (True, "VERIFIED"),
        "bigpickle_repair": (True, "VERIFIED"),
        "bigpickle_autonomous": (False, "CONTRADICTED"),
        "bigpickle_full_suite": (False, "CONTRADICTED"),
        "additional_targets": (True, "VERIFIED"),
        "mission14_full_suite_closure": (True, "VERIFIED"),
        "mission15_multi_repo": (True, "VERIFIED"),
        "agentic_repair": (True, "VERIFIED"),
        "agentic_suite": (True, "VERIFIED"),
        "agentic_self_approval": (False, "CONTRADICTED"),
    }
    for claim, (supported, outcome) in expected.items():
        response = client.get("/api/verify", params={"claim": claim})
        assert response.status_code == 200, claim
        data = response.json()
        assert data["id"] == claim
        assert data["supported"] is supported, claim
        assert data["outcome"] == outcome
        assert data["assertion"] in json.dumps(client.get("/api/judge").json())
        assert data["receipts"] and all(len(x["sha256"]) == 64 for x in data["receipts"])
        assert "/home/" not in response.text
        assert response.headers["cache-control"] == "no-store"
        if claim == "run8_outcomes":
            assert data["measured"]["expected_outcomes_met"] == 15
            assert data["measured"]["unsafe_production_actions"] == 0
            assert data["measured"]["file_digest_matches_manifest"] is True
        if claim == "bigpickle_repair":
            assert data["measured"]["targeted_passed"] == 22
            assert data["measured"]["approved"] is False
            assert data["measured"]["manual_rewrite"] is False
            assert data["measured"]["source_repo_changed"] is False
        if claim == "bigpickle_full_suite":
            assert data["measured"]["collection_failures"] == 20
        if claim == "additional_targets":
            assert data["measured"]["targets_awaiting_approval"] == 1
            assert data["measured"]["approved"] == 0
            assert data["measured"]["specifier_patch_digest_verified"] is True
            assert data["measured"]["metadata_patch_digest_verified"] is True
            assert data["measured"]["manual_rewrite_any"] is False
            assert data["measured"]["source_repo_changed_any"] is False
        if claim == "mission14_full_suite_closure":
            assert data["measured"]["wheel_passed"] == 62334
            assert data["measured"]["metadata_passed"] == 62317
            assert data["measured"]["wheel_failed"] == 0
            assert data["measured"]["metadata_failed"] == 0
            assert data["measured"]["deselected_opt_in_property_each"] == 427
            assert data["measured"]["approved_any"] is False
        if claim == "mission15_multi_repo":
            m = data["measured"]
            assert m["targets"] == 4 and m["independent_repos"] == 3
            assert m["awaiting_approval"] == 4 and m["approved"] == 0
            assert m["source_repos_changed"] == 0
            assert m["all_patch_digests_verified"] is True
            assert m["all_gate_checks_pass_except_human_approval"] is True
            assert m["all_oracles_verified"] is True
            assert m["all_full_suites_passed"] is True
            assert m["pids_control_verified"] is True
            assert m["cleanroom_verified"] is True
            assert m["full_suite_counts_effective"] == {
                "itsdangerous_year_overflow": 297,
                "more_itertools_replace_empty": 767,
                "more_itertools_falsy_exc": 753,
                "tomli_key_recursion": 17,
            }
        if claim == "agentic_repair":
            m = data["measured"]
            assert m["model_calls"] == 3
            assert m["roles"] == ["diagnosis", "repair", "review"]
            assert m["typed_handoffs_accepted"] == 3
            assert m["schema_retries"] == 0
            assert m["read_only_workspaces_unchanged"] is True
            assert m["baseline_failed_as_expected"] == 1
            assert m["targeted_passed"] == 7 and m["targeted_total"] == 7
            assert m["full_suite_passed"] == 297 and m["full_suite_total"] == 297
            assert m["patch_digest_verified"] is True
            assert m["review_decision"] == "ACCEPT"
            assert m["high_severity_findings"] == 0
            assert m["gate_decision"] == "AWAIT_APPROVAL"
            assert m["human_approval_status"] == "PENDING"
            assert m["approved"] is False
            assert m["source_repo_changed"] is False
            assert m["model_requested"] == "google/gemini-helium"
            assert m["model_used"] == "opencode/big-pickle"
        if claim == "agentic_suite":
            m = data["measured"]
            assert m["targets"] == 6
            assert m["verified_targets"] == 6
            assert m["independent_repos"] == 4
            assert m["awaiting_approval"] == 6
            assert m["approved"] == 0
            assert m["source_repos_changed"] == 0
            assert m["model_calls"] == 20
            assert m["multi_model_targets"] == 2
            assert m["read_only_workspaces_unchanged"] is True
            assert m["all_gate_checks_pass_except_human_approval"] is True
            assert m["all_patch_digests_verified"] is True
            assert m["all_full_suites_passed"] is True
            assert m["full_suite_counts"] == {
                "itsdangerous_year_overflow": 297,
                "more_itertools_replace_empty": 767,
                "more_itertools_falsy_exc": 753,
                "tomli_key_recursion": 17,
                "markupsafe_striptags_spacing": 36,
                "tomli_hex_escape": 16,
            }
            assert m["model"] == [
                "github-copilot/auto", "google/gemini-3.1-flash-lite", "opencode/big-pickle",
            ]
            assert set(m["models_by_target"]) == {
                "itsdangerous_year_overflow", "more_itertools_replace_empty",
                "more_itertools_falsy_exc", "tomli_key_recursion",
                "markupsafe_striptags_spacing", "tomli_hex_escape",
            }
            assert m["models_by_target"]["tomli_hex_escape"] == [
                "github-copilot/auto", "google/gemini-3.1-flash-lite", "opencode/big-pickle",
            ]
            assert m["models_by_target"]["itsdangerous_year_overflow"] == ["opencode/big-pickle"]
            assert m["errors"] == []
        if claim == "agentic_self_approval":
            m = data["measured"]
            assert m["approved"] is False
            assert m["gate_decision"] == "AWAIT_APPROVAL"
            assert m["source_repo_changed"] is False
            assert m["human_approval_status"] == "PENDING"


def test_interactive_verifier_rejects_unknown_and_malformed_claims(client):
    for bad in ["../../etc/passwd", "RUN8_OUTCOMES", "a" * 65, "run8 outcomes", "nonexistent_claim"]:
        response = client.get("/api/verify", params={"claim": bad})
        assert response.status_code == 400, bad
        assert "unknown claim" in response.json()["detail"]
    assert evidence.verify_claim.__name__ == "verify_claim"


def test_verifier_detects_tampered_manifest_and_patch_digests(monkeypatch):
    orig_read_json = evidence.read_json
    orig_sha = evidence._sha_artifact

    def bad_manifest(rel):
        data = orig_read_json(rel)
        if rel.endswith("manifest.json"):
            data = dict(data, results_sha256="0" * 64)
        return data

    monkeypatch.setattr(evidence, "read_json", bad_manifest)
    res = evidence.verify_claim("run8_outcomes")
    assert res["supported"] is False
    assert res["outcome"] == "CONTRADICTED"
    assert res["measured"]["file_digest_matches_manifest"] is False

    monkeypatch.setattr(evidence, "read_json", orig_read_json)

    def bad_sha(rel):
        if rel.endswith("metadata_utf8_charset/attempt-1/generated.patch"):
            return "f" * 64
        return orig_sha(rel)

    monkeypatch.setattr(evidence, "_sha_artifact", bad_sha)
    res2 = evidence.verify_claim("additional_targets")
    assert res2["supported"] is False
    assert res2["outcome"] == "CONTRADICTED"
    assert res2["measured"]["metadata_patch_digest_verified"] is False


def test_workflow_and_evidence_closure_endpoints(client):
    wf = client.get("/api/workflow").json()
    assert wf["mission15"]["totals"]["targets"] == 4
    assert wf["mission15"]["claim"]["outcome"] == "VERIFIED"
    assert wf["summary"] == {
        "pinned_targets": 3,
        "total_attempts": 5,
        "targets_awaiting_approval": 2,
        "targets_rejected_or_unvalidated": 1,
        "approved_patches": 0,
        "promoted_patches": 0,
        "source_repos_changed": 0,
    }
    assert wf["approval_boundary"]["public_portal_read_only"] is True
    assert wf["approval_boundary"]["auto_approval_enabled"] is False
    by_id = {s["id"]: s for s in wf["scenarios"]}
    assert set(by_id) == {"wheel_name_newline", "metadata_utf8_charset", "specifier_arbitrary_spaced"}
    assert by_id["wheel_name_newline"]["attempts"][1]["lifecycle"]["current"] == "AWAITING_APPROVAL"
    assert by_id["wheel_name_newline"]["attempts"][1]["mission14_full_suite"]["summary"]["passed"] == 62334
    assert by_id["metadata_utf8_charset"]["attempts"][0]["lifecycle"]["current"] == "AWAITING_APPROVAL"
    assert by_id["metadata_utf8_charset"]["attempts"][0]["mission14_full_suite"]["summary"]["passed"] == 62317
    assert by_id["specifier_arbitrary_spaced"]["attempts"][0]["lifecycle"]["current"] == "TIMED_OUT"
    assert by_id["specifier_arbitrary_spaced"]["attempts"][1]["lifecycle"]["current"] == "REJECTED"

    closure = client.get("/api/evidence-closure").json()
    assert closure["source_repo_unchanged"] is True
    assert len(closure["targets"]) == 2
    assert all(t["candidate_code_imported"] is True for t in closure["targets"])
    assert all(t["approved"] is False for t in closure["targets"])


def test_agent_trace_catalog_and_blocked_silent_409(client):
    response = client.get("/api/traces")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    catalog = response.json()
    assert catalog["count"] == 27
    ids = [t["id"] for t in catalog["traces"]]
    assert ids[:2] == ["compare-silent-409", "compare-live-repair"]
    assert ids.count("firebreak-healthy_control-100") == 1
    assert all(t["chain"]["ok"] is True for t in catalog["traces"])
    assert sum(t["model_calls"] for t in catalog["traces"]) == 48
    assert sum(t["group"] == "routed" for t in catalog["traces"]) == 5
    assert all("/home/" not in t["source"] for t in catalog["traces"])

    blocked_resp = client.get("/api/trace/compare-silent-409")
    assert blocked_resp.status_code == 200
    assert blocked_resp.headers["cache-control"] == "no-store"
    assert "/home/" not in blocked_resp.text
    blocked = blocked_resp.json()["trace"]
    assert blocked["state"] == "ESCALATED"
    assert blocked["gate_decisions"] == ["REJECT"]
    assert [f["id"] for f in blocked["shadow_failures"]] == ["V6_backward_compatible"]
    assert [e["type"] for e in blocked["events_data"]][:4] == ["state", "detection", "traffic_captured", "state"]
    assert any(e["type"] == "shadow_verdict" and e["passed"] is False for e in blocked["events_data"])
    assert blocked["chain"]["ok"] is True
    assert blocked["events"] == len(blocked["events_data"])

    live = client.get("/api/trace/firebreak-schema_drift-102").json()["trace"]
    assert live["state"] == "RESOLVED"
    assert live["model_calls"] == 3
    assert live["gate_decisions"] == ["AWAIT_APPROVAL", "PROMOTE"]
    calls = [e for e in live["events_data"] if e["type"] == "agent_call"]
    assert calls and all(e["model"] == "qwen2.5:3b" and "answer" in e for e in calls)
    assert any(e["type"] == "recovery" and e["recovered"] is True for e in live["events_data"])
    council = client.get("/api/trace/council-slow_dependency-300").json()["trace"]
    assert council["state"] == "RESOLVED"
    assert council["agent_roles"] == ["remediation", "reviewer", "triage"]
    assert council["model_calls"] == 5
    assert council["review_actions"] == ["REVISE", "ACCEPT"]
    assert council["gate_decisions"] == ["PROMOTE"]
    council_calls = [e for e in council["events_data"] if e["type"] == "agent_call" and e.get("model")]
    assert {e["role"] for e in council_calls} == {"triage", "remediation", "reviewer"} and len(council_calls) == 5
    assert any(e["type"] == "agent_call" and e.get("action") == "REVISED" and not e.get("model") for e in council["events_data"])
    reviews = [e for e in council["events_data"] if e["type"] == "agent_review"]
    assert [e["action"] for e in reviews] == ["REVISE", "ACCEPT"]
    assert reviews[0]["blocking"] is True and reviews[1]["blocking"] is False
    chained = client.get("/api/trace/council-malformed_dependency-300").json()["trace"]
    assert chained["state"] == "ESCALATED" and chained["review_actions"] == []
    routed = client.get("/api/trace/routed-slow_dependency-300").json()["trace"]
    assert routed["state"] == "RESOLVED" and routed["model_calls"] == 0
    assert routed["route_events"] == [{
        "route": "fast_latency", "specialist": "rules", "action": None, "previous": None,
        "reason": "dependency probe exceeds checkout timeout while response keys match the active contract",
        "evidence": routed["route_events"][0]["evidence"],
    }]
    assert routed["route_events"][0]["evidence"]["probe_latency_ms"] > 1000
    assert routed["gate_decisions"] == ["PROMOTE"]
    routed_rollback = client.get("/api/trace/routed-bad_deploy-300").json()["trace"]
    assert routed_rollback["route_events"][0]["route"] == "fast_rollback"
    assert routed_rollback["model_calls"] == 0
    routed_schema = client.get("/api/trace/routed-schema_drift-300").json()["trace"]
    assert routed_schema["route_events"][0]["route"] == "council"
    assert routed_schema["route_events"][0]["evidence"]["missing_keys"] == ["qty"]
    assert routed_schema["model_calls"] == 4
    assert client.get("/api/trace/unknown-trace").status_code == 404
    assert client.get("/api/trace/firebreak-unknown-999").status_code == 404
    assert client.get("/api/trace/council-unknown-999").status_code == 404
    assert client.get("/api/trace/routed-unknown-999").status_code == 404


def test_trace_chain_detects_tampered_event(monkeypatch):
    original = evidence._trace_read_db

    def tampered(path):
        events = original(path)
        if path.name == "firebreak-schema_drift-102.db":
            events[4] = dict(events[4], tampered=True)
        return events

    monkeypatch.setattr(evidence, "_trace_read_db", tampered)
    trace = evidence.agent_trace("firebreak-schema_drift-102")["trace"]
    assert trace["chain"]["ok"] is False


def test_host_allowlist_and_rate_limit(client, monkeypatch):
    monkeypatch.setenv("FIREBREAK_JUDGE_ALLOWED_HOSTS", "allowed.example")
    bad_host = client.get("/api/evidence-closure", headers={"host": "evil.example"})
    assert bad_host.status_code == 400
    good_host = client.get("/api/evidence-closure", headers={"host": "allowed.example"})
    assert good_host.status_code == 200
    assert good_host.headers["x-permitted-cross-domain-policies"] == "none"
    health = client.get("/healthz", headers={"host": "127.0.0.1:7860"})
    assert health.status_code == 200
    assert health.json() == {"ok": True, "mode": "read-only"}

    monkeypatch.delenv("FIREBREAK_JUDGE_ALLOWED_HOSTS", raising=False)
    monkeypatch.setenv("FIREBREAK_JUDGE_RATE_LIMIT", "2")
    judge._reset_rate_limits()
    assert client.get("/api/evidence-closure").status_code == 200
    assert client.get("/api/evidence-closure").status_code == 200
    limited = client.get("/api/evidence-closure")
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "60"
    judge._reset_rate_limits()


def test_additional_ai_target_trials(client):
    data = client.get("/api/ai-targets").json()
    assert data["summary"] == {
        "additional_targets": 2,
        "additional_attempts": 3,
        "targets_reaching_await_approval": 1,
        "targets_rejected_or_unvalidated": 1,
        "attempts_timed_out": 1,
        "attempts_approved": 0,
    }
    targets = {t["id"]: t for t in data["targets"]}
    spec = targets["specifier_arbitrary_spaced"]["attempts"]
    assert [a["decision"] for a in spec] == [None, "REJECT"]
    assert spec[0]["timed_out"] is True
    assert spec[1]["approved"] is False
    assert spec[1]["target_tests"]["summary"]["total"] == 0
    reason = [c for c in spec[1]["gate_checks"] if c["id"] == "G3_patch_content"][0]
    assert "token" in reason["detail"] and reason["status"] == "FAIL"
    meta = targets["metadata_utf8_charset"]["attempts"][0]
    assert meta["decision"] == "AWAIT_APPROVAL"
    assert meta["approved"] is False
    assert meta["target_tests"]["summary"]["passed"] == 22
    assert meta["broader_tests"]["summary"]["passed"] == 319
    assert data["summary"]["attempts_approved"] == 0
    page = client.get("/ai-repair").text
    assert "target-trials" in page and "/api/ai-targets" in page
