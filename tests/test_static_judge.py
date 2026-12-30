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
    assert counts == {"pages": 9, "api": 12, "verify": 11, "traces": 27}

    site = tmp_path / "site"
    assert (site / "index.html").is_file()
    assert (site / "agentic" / "index.html").is_file()
    assert (site / ".nojekyll").is_file()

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


def test_export_static_judge_build_info(tmp_path):
    exporter = _load_exporter()
    exporter.export_static(tmp_path / "site")
    info = json.loads((tmp_path / "site" / "build-info.json").read_text())
    assert info["mode"] == "static-read-only-mirror"
    assert info["counts"]["verify"] == 11
    assert "recomputed from preserved artifacts" in info["recomputation"]
