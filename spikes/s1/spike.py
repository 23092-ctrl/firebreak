"""S1 spike: fault injection -> capture -> shadow-sandbox replay of failing traffic -> invariant verdict.
Measures what the real system depends on. No LLM. Only touches containers/networks named fbs1-*."""
import json, os, random, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "data"); IMG = "python:3.14-slim"
PROD_PORT = 18481


def sh(*a, check=True):
    return subprocess.run(a, capture_output=True, text=True, check=check).stdout.strip()


def up(net, name, role, port=None, **env):
    sh("docker", "rm", "-f", name, check=False)
    args = ["docker", "run", "-d", "--name", name, "--network", net, "--network-alias", role, "--memory", "64m",
            "-v", f"{HERE}/app.py:/app.py:ro", "-v", f"{DATA}:/data", "-e", f"ROLE={role}"]
    for k, v in env.items(): args += ["-e", f"{k}={v}"]
    if port: args += ["-p", f"127.0.0.1:{port}:8000"]
    sh(*args, IMG, "python", "/app.py")


def wait(url, timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            urllib.request.urlopen(url, timeout=1).read(); return time.time() - t0
        except Exception: time.sleep(0.05)
    raise RuntimeError(f"not healthy: {url}")


def post(port, body, timeout=5):
    t0 = time.perf_counter()
    rq = urllib.request.Request(f"http://127.0.0.1:{port}/checkout", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r: code = r.status
    except urllib.error.HTTPError as e: code = e.code
    except Exception: code = 599
    return code, (time.perf_counter() - t0) * 1000


def traffic(n, seed):
    rng = random.Random(seed)
    return [dict(sku=f"sku{rng.randint(1,20)}", qty=rng.randint(1, 3), **({"coupon": {"pct": 10}} if rng.random() < 0.5 else {})) for _ in range(n)]


def stack(prefix, port, checkout_env, inv_env):
    net = f"{prefix}-net"; sh("docker", "network", "create", "--internal" if "shadow" in prefix else "--driver=bridge", net, check=False)
    up(net, f"{prefix}-inventory", "inventory", **inv_env)
    up(net, f"{prefix}-checkout", "checkout", port=port, **checkout_env)
    return net


def teardown(prefix):
    sh("docker", "rm", "-f", f"{prefix}-checkout", f"{prefix}-inventory", check=False); sh("docker", "network", "rm", f"{prefix}-net", check=False)


def shadow_verify(candidate_env, inv_env, failing, regression, port):
    """Ephemeral sandbox: start candidate, replay failing + regression requests, check invariants."""
    t0 = time.time(); prefix = f"fbs1-shadow-{port}"
    # internal networks have no published-port path on some setups; use a normal bridge but unique name
    net = f"{prefix}-net"; sh("docker", "network", "create", net, check=False)
    up(net, f"{prefix}-inventory", "inventory", **inv_env); up(net, f"{prefix}-checkout", "checkout", port=port, **candidate_env)
    t_ready = wait(f"http://127.0.0.1:{port}/health")
    rf = [post(port, json.loads(r["body"])) for r in failing]; rr = [post(port, b) for b in regression]
    teardown(prefix)
    err = lambda rs: sum(c >= 500 for c, _ in rs) / max(len(rs), 1)
    p95 = lambda rs: sorted(ms for _, ms in rs)[int(0.95 * (len(rs) - 1))] if rs else 0
    ok = err(rf) == 0 and err(rr) == 0 and p95(rf + rr) < 500
    return dict(pass_=ok, failing_err=err(rf), regression_err=err(rr), p95_ms=round(p95(rf + rr), 1),
                sandbox_ready_s=round(t_ready, 2), total_s=round(time.time() - t0, 2))


def main():
    os.makedirs(DATA, exist_ok=True); log = os.path.join(DATA, "traffic.jsonl"); open(log, "w").close()
    teardown("fbs1-prod"); results = {}
    t0 = time.time(); stack("fbs1-prod", PROD_PORT, dict(APP_VERSION="v1", TRAFFIC_LOG="/data/traffic.jsonl"), {})
    results["prod_cold_start_s"] = round(wait(f"http://127.0.0.1:{PROD_PORT}/health") + 0, 2)
    base = [post(PROD_PORT, b) for b in traffic(60, 1)]
    results["baseline_err"] = sum(c >= 500 for c, _ in base) / len(base)

    scenarios = {
        "bad_deploy_v2": (dict(APP_VERSION="v2"), {}),
        "schema_drift": (dict(APP_VERSION="v1"), dict(FAULT="schema_drift")),
        "slow_dependency": (dict(APP_VERSION="v1", INV_TIMEOUT="1.0"), dict(FAULT="slow")),
    }
    # candidate fixes per scenario: (label, checkout env, inventory env). Includes deliberately WRONG fixes.
    candidates = {
        "bad_deploy_v2": [("restart_same_version", dict(APP_VERSION="v2"), {}), ("rollback_to_v1", dict(APP_VERSION="v1"), {})],
        "schema_drift": [("raise_timeout", dict(APP_VERSION="v1", INV_TIMEOUT="3.0"), dict(FAULT="schema_drift")),
                         ("rollback_inventory", dict(APP_VERSION="v1"), {})],
        "slow_dependency": [("raise_timeout_3s", dict(APP_VERSION="v1", INV_TIMEOUT="3.0"), dict(FAULT="slow")),
                            ("restart_inventory_healthy", dict(APP_VERSION="v1"), {})],
    }
    for name, (cenv, ienv) in scenarios.items():
        open(log, "w").close(); teardown("fbs1-prod")
        stack("fbs1-prod", PROD_PORT, dict(cenv, TRAFFIC_LOG="/data/traffic.jsonl"), ienv); wait(f"http://127.0.0.1:{PROD_PORT}/health")
        live = [post(PROD_PORT, b) for b in traffic(40, 7)]
        recs = [json.loads(l) for l in open(log)]
        failing = [r for r in recs if r["status"] >= 500]
        regression = [json.loads(r["body"]) for r in recs if r["status"] < 500][:20] or traffic(10, 99)
        row = dict(live_err=round(sum(c >= 500 for c, _ in live) / len(live), 2), captured=len(recs), failing_captured=len(failing),
                   statuses=sorted({r["status"] for r in recs}), candidates={})
        for i, (label, ce, ie) in enumerate(candidates[name]):
            row["candidates"][label] = shadow_verify(ce, ie, failing, regression, 18490 + i)
        results[name] = row
    teardown("fbs1-prod"); results["total_s"] = round(time.time() - t0, 1)
    print(json.dumps(results, indent=1))
    json.dump(results, open(os.path.join(HERE, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    try: main()
    finally:
        for c in sh("docker", "ps", "-a", "--format", "{{.Names}}", check=False).split():
            if c.startswith("fbs1-"): sh("docker", "rm", "-f", c, check=False)
        for n in sh("docker", "network", "ls", "--format", "{{.Name}}", check=False).split():
            if n.startswith("fbs1-"): sh("docker", "network", "rm", n, check=False)
