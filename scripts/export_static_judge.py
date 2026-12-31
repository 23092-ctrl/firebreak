#!/usr/bin/env python3
"""Export a read-only static mirror of the judge portal for static hosting.

Every API response is recomputed from the preserved artifacts at export time and
written as JSON. The exported pages use relative URLs so they work under a
project subpath such as GitHub Pages' /firebreak/.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from firebreak.judge import _reset_rate_limits, app

WEB = ROOT / "web"

PAGES = {
    "judge.html": "",
    "compare.html": "compare",
    "repo.html": "repo-guard",
    "ai-repair.html": "ai-repair",
    "workflow.html": "workflow",
    "mission15.html": "mission15",
    "agentic.html": "agentic",
    "playground.html": "playground",
    "traces.html": "traces",
    "live.html": "live",
}

API_PATHS = [
    "judge",
    "workflow",
    "traces",
    "mission15",
    "agentic-repair",
    "ai-repair",
    "ai-targets",
    "evidence-closure",
    "compare",
    "repo-guard",
    "repo-guard-llm",
    "live",
]

_PAGE_NAMES = {name for name in PAGES.values() if name}


def _rewrite_html(html: str, base: str) -> str:
    s = html
    s = s.replace(
        "fetch(`/api/verify?claim=${encodeURIComponent(id)}`",
        f"fetch(`{base}api/verify/${{encodeURIComponent(id)}}.json`",
    )
    s = s.replace(
        "fetch(`/api/verify?claim=${encodeURIComponent(claimId)}`",
        f"fetch(`{base}api/verify/${{encodeURIComponent(claimId)}}.json`",
    )
    s = s.replace(
        "fetch('/api/trace/' + encodeURIComponent(id))",
        f"fetch('{base}api/trace/' + encodeURIComponent(id) + '.json')",
    )
    s = re.sub(
        r'(?P<q>["\'])/api/verify\?claim=(?P<id>[a-z0-9_]+)(?P=q)',
        lambda m: f"{m.group('q')}{base}api/verify/{m.group('id')}.json{m.group('q')}",
        s,
    )
    s = re.sub(
        r'(?P<q>["\'])/api/(?P<name>[a-z0-9_-]+)(?P=q)',
        lambda m: f"{m.group('q')}{base}api/{m.group('name')}.json{m.group('q')}",
        s,
    )
    s = re.sub(
        r'(?P<q>["\'])/healthz(?P=q)',
        lambda m: f"{m.group('q')}{base}api/healthz.json{m.group('q')}",
        s,
    )

    def page_repl(m: re.Match[str]) -> str:
        q, name, tail = m.group("q"), m.group("name"), m.group("tail") or ""
        if name == "":
            return f"{q}{base}index.html{q}"
        if name in _PAGE_NAMES:
            return f"{q}{base}{name}/index.html{tail}{q}"
        return m.group(0)

    s = re.sub(
        r'(?P<q>["\'])/(?P<name>[a-z0-9-]*)(?P<tail>\?[^"\']*)?(?P=q)',
        page_repl,
        s,
    )
    return s


def _source_commit() -> str:
    raw = os.environ.get("GITHUB_SHA", "").strip()
    if raw:
        return raw
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return "unknown"


def _write_json(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def export_static(out_dir: str | Path) -> dict[str, int]:
    out = Path(out_dir).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    _reset_rate_limits()
    client = TestClient(app)
    counts = {"pages": 0, "api": 0, "verify": 0, "traces": 0}

    for source, route in PAGES.items():
        html = (WEB / source).read_text(encoding="utf-8")
        base = "" if route == "" else "../"
        rendered = _rewrite_html(html, base)
        if route == "":
            target = out / "index.html"
        else:
            target = out / route / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
        counts["pages"] += 1

    for name in API_PATHS:
        resp = client.get(f"/api/{name}")
        if resp.status_code != 200:
            raise RuntimeError(f"/api/{name} returned {resp.status_code}: {resp.text[:200]}")
        _write_json(out / "api" / f"{name}.json", resp.content)
        counts["api"] += 1

    health = client.get("/healthz")
    if health.status_code != 200:
        raise RuntimeError(f"/healthz returned {health.status_code}")
    _write_json(out / "api" / "healthz.json", health.content)
    counts["api"] += 1

    judge = client.get("/api/judge")
    if judge.status_code != 200:
        raise RuntimeError("/api/judge unavailable")
    claims = judge.json().get("claims", [])
    for item in claims:
        claim_id = item["id"]
        resp = client.get("/api/verify", params={"claim": claim_id})
        if resp.status_code != 200:
            raise RuntimeError(f"/api/verify?claim={claim_id} returned {resp.status_code}")
        _write_json(out / "api" / "verify" / f"{claim_id}.json", resp.content)
        counts["verify"] += 1

    traces = client.get("/api/traces")
    if traces.status_code != 200:
        raise RuntimeError("/api/traces unavailable")
    for item in traces.json().get("traces", []):
        trace_id = item["id"]
        resp = client.get(f"/api/trace/{quote(trace_id, safe='')}")
        if resp.status_code != 200:
            raise RuntimeError(f"/api/trace/{trace_id} returned {resp.status_code}")
        filename = quote(trace_id, safe="")
        _write_json(out / "api" / "trace" / f"{filename}.json", resp.content)
        counts["traces"] += 1

    bundle_evidence = ROOT / "results" / "gate_bundle_evidence"
    if bundle_evidence.is_dir():
        shutil.copytree(bundle_evidence, out / "gate-bundle")
        counts["bundle_files"] = sum(
            1 for item in (out / "gate-bundle").rglob("*") if item.is_file()
        )

    build_info = {
        "mode": "static-read-only-mirror",
        "source_commit": _source_commit(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "recomputation": "API JSON values were recomputed from preserved artifacts at export time; the local/Docker judge recomputes per request.",
        "counts": counts,
    }
    (out / "build-info.json").write_text(json.dumps(build_info, indent=2) + "\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="site", help="output directory (default: site)")
    args = parser.parse_args()
    counts = export_static(args.out)
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
