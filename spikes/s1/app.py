"""Spike target app (stdlib only). ROLE=inventory|checkout. Behaviour switches come from env so a 'deploy'
is a container restart with new env. Checkout appends every request/response to /data/traffic.jsonl."""
import json, os, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROLE = os.environ["ROLE"]; VERSION = os.environ.get("APP_VERSION", "v1")
FAULT = os.environ.get("FAULT", "none"); INV = os.environ.get("INVENTORY_URL", "http://inventory:8000")
TIMEOUT = float(os.environ.get("INV_TIMEOUT", "1.0")); LOG = os.environ.get("TRAFFIC_LOG", "")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def reply(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health": return self.reply(200, {"ok": True, "role": ROLE, "version": VERSION, "fault": FAULT})
        if ROLE == "inventory" and self.path.startswith("/stock/"):
            sku = self.path.rsplit("/", 1)[1]
            if FAULT == "slow": time.sleep(2.0)
            if FAULT == "schema_drift": return self.reply(200, {"item": sku, "quantity": 7})
            return self.reply(200, {"sku": sku, "qty": 7})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if ROLE != "checkout" or self.path != "/checkout": return self.reply(404, {"error": "not found"})
        t0 = time.perf_counter(); body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            req = json.loads(body)
            with urllib.request.urlopen(f"{INV}/stock/{req['sku']}", timeout=TIMEOUT) as r: stock = json.loads(r.read())
            qty = stock["qty"]                                   # KeyError under schema drift
            price = 10.0 * req["qty"]
            if VERSION == "v2": price *= 1 - req["coupon"]["pct"] / 100   # bad deploy: coupon assumed present
            code, out = (200, {"ok": True, "total": round(price, 2)}) if qty >= req["qty"] else (409, {"ok": False, "error": "out of stock"})
        except (urllib.error.URLError, TimeoutError) as e:
            code, out = 504, {"ok": False, "error": f"inventory timeout: {e}"}
        except Exception as e:
            code, out = 500, {"ok": False, "error": f"{type(e).__name__}: {e}"}
        self.reply(code, out)
        if LOG:
            with open(LOG, "a") as f:
                f.write(json.dumps(dict(t=time.time(), method="POST", path=self.path, body=body.decode(), status=code,
                                        ms=round((time.perf_counter() - t0) * 1000, 1), version=VERSION)) + "\n")


ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()
