"""Focused browser tests against the real read-only Judge Portal via Playwright + Chromium."""
from __future__ import annotations

import functools
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn

from firebreak import judge


@functools.lru_cache(maxsize=1)
def _playwright_python() -> str | None:
    candidates = [
        os.environ.get("FIREBREAK_PLAYWRIGHT_PYTHON"),
        "/usr/bin/python3",
        sys.executable,
    ]
    seen: set[str] = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if candidate != sys.executable and not Path(candidate).is_file():
            continue
        probe = subprocess.run(
            [candidate, "-c", "import playwright.sync_api"],
            capture_output=True,
            text=True,
        )
        if probe.returncode == 0:
            return candidate
    return None


@functools.lru_cache(maxsize=1)
def _chromium_executable() -> str | None:
    explicit = os.environ.get("FIREBREAK_CHROMIUM")
    if explicit:
        return explicit if Path(explicit).is_file() else None
    candidates = [
        "/usr/bin/chromium",
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    # Fallback to Playwright's bundled Chromium (installed by CI via
    # `python -m playwright install chromium`).
    py = _playwright_python()
    if not py:
        return None
    probe = subprocess.run(
        [
            py,
            "-c",
            (
                "from playwright.sync_api import sync_playwright\n"
                "import os\n"
                "p = sync_playwright().start()\n"
                "path = p.chromium.executable_path\n"
                "p.stop()\n"
                "print(path if path and os.path.exists(path) else '')\n"
            ),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if probe.returncode == 0:
        path = probe.stdout.strip().splitlines()[-1] if probe.stdout.strip() else ""
        if path and Path(path).is_file():
            return path
    return None


def _browser_available() -> bool:
    return bool(_playwright_python() and _chromium_executable())


pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(
        not _browser_available(),
        reason="Playwright and Chromium are required for browser tests",
    ),
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def judge_url():
    judge._reset_rate_limits()
    port = _free_port()
    config = uvicorn.Config(judge.app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/healthz", timeout=1.0) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("judge server did not start in time")
    yield url
    server.should_exit = True
    thread.join(timeout=5.0)
    judge._reset_rate_limits()


def _run_playwright(script: str, base_url: str) -> dict:
    tmp_dir = Path(tempfile.mkdtemp(prefix="fb-pw-xdg-"))
    try:
        py = _playwright_python()
        assert py, "Playwright Python interpreter not found"
        env = dict(
            os.environ,
            XDG_CONFIG_HOME=str(tmp_dir / "config"),
            XDG_CACHE_HOME=str(tmp_dir / "cache"),
            FB_JUDGE_URL=base_url,
            FB_CHROMIUM=_chromium_executable() or "",
        )
        proc = subprocess.run(
            [py, "-c", script],
            capture_output=True,
            text=True,
            timeout=90,
            env=env,
        )
        assert proc.returncode == 0, f"playwright script failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        return json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_all_judge_routes_render_cleanly_desktop_and_mobile(judge_url):
    script = """
import json, os, time
from playwright.sync_api import sync_playwright

base = os.environ["FB_JUDGE_URL"]
chromium = os.environ.get("FB_CHROMIUM") or None
routes = ["/", "/agentic", "/playground", "/traces", "/workflow", "/mission15", "/ai-repair", "/compare", "/repo-guard", "/live"]
report = {"desktop": {}, "mobile": {}}

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=chromium,
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    for mode, vp, check_routes in [
        ("desktop", {"width": 1440, "height": 900}, routes),
        ("mobile", {"width": 390, "height": 844}, ["/", "/agentic", "/playground", "/traces"]),
    ]:
        ctx = browser.new_context(viewport=vp, device_scale_factor=1)
        page = ctx.new_page()
        for route in check_routes:
            console_errs, page_errs, failed_reqs = [], [], []
            page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errs.append(str(e)))
            page.on("requestfailed", lambda r: failed_reqs.append(f"{r.url}: {r.failure}"))
            resp = page.goto(base + route, wait_until="networkidle")
            page.wait_for_timeout(150)
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            report[mode][route] = {
                "status": resp.status if resp else None,
                "console_errors": list(console_errs),
                "page_errors": list(page_errs),
                "failed_requests": list(failed_reqs),
                "overflow": bool(overflow),
                "object_coercion_bug": "[object " in page.locator("body").inner_text(),
                "title": page.title(),
            }
            page.remove_listener("console", page.listeners("console")[-1]) if False else None
            # Fresh page per route avoids listener accumulation
            page.close()
            page = ctx.new_page()
        ctx.close()
    browser.close()
print(json.dumps(report))
"""
    report = _run_playwright(script, judge_url)
    for mode in ("desktop", "mobile"):
        for route, info in report[mode].items():
            assert info["status"] == 200, (mode, route, info)
            assert info["console_errors"] == [], (mode, route, info)
            assert info["page_errors"] == [], (mode, route, info)
            assert info["failed_requests"] == [], (mode, route, info)
            assert info["overflow"] is False, (mode, route, info)
            assert info["object_coercion_bug"] is False, (mode, route, info)


def test_judge_overview_and_agentic_four_oss_cases_interactive(judge_url):
    script = """
import json, os, time
from playwright.sync_api import sync_playwright

base = os.environ["FB_JUDGE_URL"]
chromium = os.environ.get("FB_CHROMIUM") or None
out = {}
def wait_text(page, selector, needle, timeout=10):
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        last = page.locator(selector).inner_text()
        if needle in last:
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"timeout waiting for {needle!r} in {selector}: {last!r}")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=chromium,
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)


    page.goto(base + "/", wait_until="networkidle")
    page.wait_for_selector('#claim-list button[data-claim="agentic_suite"]')
    out["hero_text"] = page.locator(".hero .lead").inner_text()
    out["gate_bundle"] = page.locator("#gate-bundle").inner_text()
    out["gate_bundle_href"] = page.locator('#gate-bundle a[download]').get_attribute("href")
    out["agentic_card"] = page.locator("#agentic-proof .evidence").inner_text()
    page.click('button[data-claim="agentic_suite"]')
    wait_text(page, '#verify-result', 'VERIFIED')
    out["verify_suite"] = page.locator("#verify-result").inner_text()
    page.click('button[data-claim="agentic_self_approval"]')
    wait_text(page, '#verify-result', 'CONTRADICTED')
    out["verify_self_approval"] = page.locator("#verify-result").inner_text()

    # Check deep link + interactive switching across all 6 OSS repair cases
    page.goto(base + "/agentic?target=tomli_key_recursion", wait_until="networkidle")
    page.wait_for_selector(".case-btn")
    out["deeplink_label"] = page.locator("#selected-label").inner_text()
    cases = {}
    for cid in [
        "itsdangerous_year_overflow",
        "more_itertools_replace_empty",
        "more_itertools_falsy_exc",
        "tomli_key_recursion",
        "markupsafe_striptags_spacing",
        "tomli_hex_escape",
    ]:
        page.click(f'button.case-btn[data-case-id="{cid}"]')
        wait_text(page, '#selected-label', cid)
        cases[cid] = {
            "selected_label": page.locator("#selected-label").inner_text(),
            "approval_box": page.locator("#approval-boundary").inner_text(),
            "target_box": page.locator("#target").inner_text(),
            "diagnosis": page.locator("#diagnosis-summary").inner_text(),
            "review": page.locator("#review-summary").inner_text(),
            "patch_meta": page.locator("#patch-meta").inner_text(),
            "patch_diff": page.locator("#patch-diff").inner_text(),
            "tests": page.locator("#tests").inner_text(),
            "hash_verify": page.locator("#hash-verify").inner_text(),
            "calls_rows": page.locator("#calls tr").count(),
            "trace_rows": page.locator("#runner-trace tr").count(),
            "gate_rows": page.locator("#checks tr").count(),
            "gate_statuses": page.locator("#checks tr td:nth-child(2)").all_inner_texts(),
            "suite_text": page.locator("#suite").inner_text(),
            "object_coercion_bug": "[object " in page.locator("body").inner_text(),
        }
    out["cases"] = cases
    out["errors"] = errors
    ctx.close()
    browser.close()
print(json.dumps(out))
"""
    out = _run_playwright(script, judge_url)
    assert out["errors"] == []
    assert "AI proposes the repair. Agent roles challenge it. Firebreak verifies it. Humans retain control." in out["hero_text"]
    gate_upper = out["gate_bundle"].upper()
    assert "AI PROPOSES A REPAIR" in gate_upper
    assert "HASH-BOUND, NOT DIGITALLY SIGNED" in gate_upper
    assert "INDEPENDENT VERIFIER INSPECTS THE PROOF" in gate_upper
    assert "HUMAN RETAINS FINAL AUTHORITY" in gate_upper
    assert "AWAIT_APPROVAL" in gate_upper
    assert out["gate_bundle_href"] == "gate-bundle/firebreak-gate-bundle.tar.gz"
    assert "6/6" in out["agentic_card"]
    assert "VERIFIED" in out["verify_suite"]
    assert "CONTRADICTED" in out["verify_self_approval"]
    assert "tomli_key_recursion" in out["deeplink_label"]

    expected_suite = {
        "itsdangerous_year_overflow": ("pallets/itsdangerous", "297/297"),
        "more_itertools_replace_empty": ("more-itertools/more-itertools", "767/767"),
        "more_itertools_falsy_exc": ("more-itertools/more-itertools", "753/753"),
        "tomli_key_recursion": ("hukkin/tomli", "17/17"),
        "markupsafe_striptags_spacing": ("pallets/markupsafe", "36/36"),
        "tomli_hex_escape": ("hukkin/tomli", "16/16"),
    }
    for cid, (repo_name, full_count) in expected_suite.items():
        c = out["cases"][cid]
        assert cid in c["selected_label"]
        assert repo_name in c["target_box"]
        assert "Original defect:" in c["target_box"]
        assert "ROOT_CAUSE_IDENTIFIED" in c["diagnosis"]
        assert "ACCEPT" in c["review"]
        assert "diff --git" in c["patch_diff"]
        assert full_count in c["tests"]
        assert "VERIFIED" in c["hash_verify"]
        assert "AWAIT_APPROVAL" in c["approval_box"]
        approval_lower = c["approval_box"].lower()
        assert "approved=false" in approval_lower
        assert "source_repo_changed=false" in approval_lower
        assert c["calls_rows"] >= 3
        assert c["trace_rows"] >= c["calls_rows"] + 4
        assert "Diagnosis model" in c["target_box"]
        assert "Review model" in c["target_box"]
        assert c["gate_rows"] >= 8
        assert any(s in ("PASS", "PENDING") for s in c["gate_statuses"])
        assert "AWAIT_APPROVAL" in c["suite_text"]
        suite_lower = c["suite_text"].lower()
        assert "false" in suite_lower and "yes" in suite_lower
        assert c["object_coercion_bug"] is False


def test_playground_and_trace_explorer_interactive(judge_url):
    script = """
import json, os, time
from playwright.sync_api import sync_playwright

base = os.environ["FB_JUDGE_URL"]
chromium = os.environ.get("FB_CHROMIUM") or None
out = {}
def wait_text(page, selector, needle, timeout=10):
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        last = page.locator(selector).inner_text()
        if needle in last:
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"timeout waiting for {needle!r} in {selector}: {last!r}")

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=chromium,
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)


    page.goto(base + "/playground", wait_until="networkidle")
    wait_text(page, '#sha-match', 'MATCH')
    out["pg_initial"] = page.locator("#sha-match").inner_text()
    page.click('[data-tab="gate"]')
    page.click('[data-attack="byte"]')
    wait_text(page, '#sha-match', 'MISMATCH')
    out["pg_tamper_sha"] = page.locator("#sha-match").inner_text()
    out["pg_tamper_gate"] = page.locator("#gate-decision").inner_text()
    page.click('[data-attack="reset"]')
    page.click('[data-attack="token"]')
    out["pg_token_gate"] = page.locator("#gate-decision").inner_text()
    page.click('[data-tab="chain"]')
    out["chain_before"] = page.locator("#chain-msg").inner_text()
    page.click('#btn-flip-approved')
    wait_text(page, '#chain-msg', 'CHAIN BROKEN')
    out["chain_after"] = page.locator("#chain-msg").inner_text()

    page.goto(base + "/traces?id=council-slow_dependency-300", wait_until="networkidle")
    wait_text(page, '#detail', 'SLOW DEPENDENCY')
    out["council_detail"] = page.locator("#detail").inner_text()
    page.click('a.trace-link[data-id="routed-slow_dependency-300"]')
    wait_text(page, '#detail', 'fast_latency')
    out["routed_detail"] = page.locator("#detail").inner_text()
    out["errors"] = errors
    ctx.close()
    browser.close()
print(json.dumps(out))
"""
    out = _run_playwright(script, judge_url)
    assert out["errors"] == []
    assert "MATCH" in out["pg_initial"]
    assert "MISMATCH" in out["pg_tamper_sha"]
    assert out["pg_tamper_gate"] == "REJECT"
    assert out["pg_token_gate"] == "REJECT"
    assert "INTACT" in out["chain_before"]
    assert "CHAIN BROKEN" in out["chain_after"]
    assert "REVISE" in out["council_detail"] and "ACCEPT" in out["council_detail"]
    assert "fast_latency" in out["routed_detail"]
