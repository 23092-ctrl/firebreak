from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_exporter():
    spec = importlib.util.spec_from_file_location(
        "export_static_judge", ROOT / "scripts" / "export_static_judge.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_export_static_judge_writes_pages_and_recomputed_api(tmp_path):
    exporter = _load_exporter()
    counts = exporter.export_static(tmp_path / "site")
    assert counts == {"pages": 10, "api": 13, "verify": 11, "traces": 27, "bundle_files": 7}

    site = tmp_path / "site"
    assert (site / "index.html").is_file()
    assert (site / "agentic" / "index.html").is_file()
    assert (site / ".nojekyll").is_file()
    assert (site / "gate-bundle" / "firebreak-gate-bundle.tar.gz").is_file()
    assert (site / "gate-bundle" / "base" / "math_utils.py").is_file()
    assert (site / "gate-bundle" / "external_consumer" / "verify_from_outside.sh").is_file()
    import hashlib
    assert hashlib.sha256((site / "gate-bundle" / "firebreak-gate-bundle.tar.gz").read_bytes()).hexdigest() == "9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf"

    judge = json.loads((site / "api" / "judge.json").read_text())
    assert len(judge["claims"]) == 11
    suite = json.loads((site / "api" / "verify" / "agentic_suite.json").read_text())
    assert suite["outcome"] == "VERIFIED"
    self_approval = json.loads(
        (site / "api" / "verify" / "agentic_self_approval.json").read_text()
    )
    assert self_approval["outcome"] == "CONTRADICTED"
    traces = json.loads((site / "api" / "traces.json").read_text())["traces"]
    assert len(traces) == 27
    assert (site / "api" / "trace" / f"{traces[0]['id']}.json").is_file()
    assert json.loads((site / "api" / "healthz.json").read_text())["mode"] == "read-only"


def test_export_static_judge_uses_relative_links_only(tmp_path):
    exporter = _load_exporter()
    exporter.export_static(tmp_path / "site")
    site = tmp_path / "site"
    for page in site.rglob("*.html"):
        html = page.read_text()
        assert 'href="/' not in html, page
        assert 'src="/' not in html, page
        assert 'fetch("/api' not in html, page
        assert "fetch('/api" not in html, page
        assert "fetch(`/api" not in html, page
    agentic = (site / "agentic" / "index.html").read_text()
    assert 'href="../index.html"' in agentic
    assert 'href="../workflow/index.html"' in agentic
    assert 'fetch("../api/agentic-repair.json")' in agentic
    traces = (site / "traces" / "index.html").read_text()
    assert "fetch('../api/trace/' + encodeURIComponent(id) + '.json')" in traces
    workflow = (site / "workflow" / "index.html").read_text()
    assert 'fetch(`../api/verify/${encodeURIComponent(claimId)}.json`)' in workflow
    root = (site / "index.html").read_text()
    assert 'fetch("api/judge.json"' in root
    assert 'href="agentic/index.html"' in root
    assert 'id="gate-bundle"' in root
    assert 'href="gate-bundle/firebreak-gate-bundle.tar.gz" download' in root
    assert "hash-bound, not digitally signed" in root
    assert "9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf" in root


def test_export_static_judge_has_no_secrets_or_misleading_live_state(tmp_path):
    import re

    exporter = _load_exporter()
    exporter.export_static(tmp_path / "site")
    site = tmp_path / "site"
    patterns = {
        "google_key": re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
        "bearer": re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{12,}"),
        "home_path": re.compile(r"/home/[A-Za-z0-9_\-]+"),
        "live_tmp_path": re.compile(r"/tmp/fb-|fb-live-"),
        "key_assignment": re.compile(
            r"(?i)(api[_-]?key|gemini_api_key|firebreak_live_api_key)"
            r"[\"']?\s*[:=]\s*[\"'][A-Za-z0-9_\-]{12,}"
        ),
    }
    for path in site.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for name, rx in patterns.items():
            assert not rx.search(text), f"{name} leaked in {path.relative_to(site)}"
    live = json.loads((site / "api" / "live.json").read_text())
    assert live["enabled"] is False and live["mode"] == "read-only"
    cached = live["last_success"]
    assert cached["run_id"] == "df2c0b485061" and cached["source"] == "archive"
    assert cached["result"]["state"] == "AWAITING_APPROVAL"
    assert cached["result"]["approved"] is False
    assert cached["result"]["stub"] is False
    assert cached["result"]["execution"]["real_model_calls"] is True
    assert cached["finished_at"] == "2026-12-31T07:15:30Z"
    assert cached["result"]["models"]["models_used_by_role"]["repair"] == [
        "gemini-3.5-flash", "gemini-3.1-flash-lite"
    ]
    assert cached["result"]["models"]["models_used_by_role"]["review"] == [
        "gemini-3.6-flash", "gemini-3.1-flash-lite"
    ]
    assert cached["result"]["models"]["fallbacks_used"] == 2
    assert cached["result"]["models"]["retry_events"] == 0
    html = (site / "live" / "index.html").read_text()
    assert "archived history, not a new live run" in html
    assert "not executed now" in html
    assert 'id="run-btn" type="button" disabled' in html


def test_export_static_judge_build_info(tmp_path):
    exporter = _load_exporter()
    exporter.export_static(tmp_path / "site")
    info = json.loads((tmp_path / "site" / "build-info.json").read_text())
    assert info["mode"] == "static-read-only-mirror"
    assert info["counts"]["verify"] == 11
    assert info["counts"]["bundle_files"] == 7
    assert "recomputed from preserved artifacts" in info["recomputation"]
