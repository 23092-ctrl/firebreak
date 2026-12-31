#!/usr/bin/env python3
"""Run one bounded live repair locally (same code path as the hosted live mode)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from firebreak.live_run import LiveConfig, LiveManager  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive-dir", default=str(ROOT / "results" / "live_runs"))
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--fake", action="store_true", help="use a deterministic stub model (no network)")
    ns = ap.parse_args()
    if not ns.fake:
        os.environ["FIREBREAK_LIVE_ENABLED"] = "1"
        os.environ["FIREBREAK_LIVE_ARCHIVE_DIR"] = ns.archive_dir
        config = LiveConfig.from_env()
        if not config.api_key:
            raise SystemExit("live runs need FIREBREAK_LIVE_API_KEY or GEMINI_API_KEY")
        manager = LiveManager(config)
    else:
        from tests.test_live_run import StubRunner  # type: ignore

        print(json.dumps({
            "warning": "STUB RUN: deterministic stub runner, no network, no real model calls. "
                       "This is not a real live model run and is excluded from last-success caching."
        }), flush=True)
        base = LiveConfig.from_env()
        config = LiveConfig(
            enabled=True, api_key="stub", target=base.target, role_models=base.role_models,
            quota=base.quota, role_timeout_s=base.role_timeout_s,
            tool_timeout_s=base.tool_timeout_s, runs_per_ip_hour=base.runs_per_ip_hour,
            daily_runs=base.daily_runs, max_tool_rounds=base.max_tool_rounds,
            archive_dir=ns.archive_dir, test_isolation=base.test_isolation,
            sandbox_image=base.sandbox_image,
        )
        manager = LiveManager(
            config,
            runner_factory=lambda work_dir, target, cfg, on_event: StubRunner(
                work_dir, target, cfg, on_event),
        )
    submitted = manager.submit("local-script")
    run_id = submitted["run_id"]
    print(json.dumps({"submitted": submitted}), flush=True)
    deadline = time.time() + ns.timeout
    while time.time() < deadline:
        time.sleep(3)
        run = manager.get(run_id)
        print(json.dumps({"stage": run["stage"], "status": run["status"],
                          "model_calls": run.get("model_calls")}), flush=True)
        if run["status"] in ("completed", "failed"):
            result = run.get("result") or {}
            print(json.dumps({
                "run_id": run_id, "status": run["status"], "error": run.get("error"),
                "state": result.get("state"), "gate": (result.get("gate") or {}).get("decision"),
                "approved": result.get("approved"),
                "checks": [(c["id"], c["status"]) for c in ((result.get("gate") or {}).get("checks") or [])],
                "full_suite": result.get("full_suite"),
                "accepted_patch_sha256": (result.get("accepted") or {}).get("patch_sha256"),
                "elapsed_s": run.get("elapsed_s"),
            }, indent=2), flush=True)
            return 0 if result.get("state") == "AWAITING_APPROVAL" else 2
    print("timeout waiting for live run", file=sys.stderr)
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
