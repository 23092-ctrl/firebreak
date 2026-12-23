"""checkout service, release v2 (discount refactor). Stdlib only. Persists orders in SQLite, captures traffic, exposes metrics."""
import json, os, sqlite3, threading, time, traceback, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RELEASE = os.environ.get("RELEASE", "v1")
INVENTORY_URL = os.environ.get("INVENTORY_URL", "http://inventory:8000")
INV_TIMEOUT = float(os.environ.get("INV_TIMEOUT", "1.0"))
FALLBACK = os.environ.get("FALLBACK", "off")          # "accept_pending": accept order when inventory is unavailable
DATA = os.environ.get("DATA_DIR", "/data")
PRICE = 10.0
LOCK = threading.Lock()
METRICS = {"requests": 0, "by_status": {}, "latency_ms": []}


def db():
    c = sqlite3.connect(os.path.join(DATA, "orders.db"), timeout=5)
    c.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, sku TEXT, qty INT, total REAL, status TEXT, ts REAL)")
    return c


def log(kind, **kw):
    with LOCK, open(os.path.join(DATA, f"{kind}.jsonl"), "a") as f:
        f.write(json.dumps(dict(ts=time.time(), release=RELEASE, **kw)) + "\n")


def fetch_stock(sku):
    with urllib.request.urlopen(f"{INVENTORY_URL}/stock/{sku}", timeout=INV_TIMEOUT) as r:
        return json.loads(r.read())


def checkout(req):
    sku, qty = req["sku"], int(req["qty"])
    total = PRICE * qty
    discount = req["coupon"]["pct"] / 100          # v2: unified discount handling
    total *= 1 - discount
    try:
        stock = fetch_stock(sku)
        available = stock["qty"]
        status = "confirmed" if available >= qty else None
    except (urllib.error.URLError, TimeoutError):
        if FALLBACK != "accept_pending":
            raise
        status = "pending_stock_check"
    if status is None:
        return 409, {"ok": False, "error": "out of stock"}
    with db() as c:
        oid = c.execute("INSERT INTO orders(sku, qty, total, status, ts) VALUES (?,?,?,?,?)", (sku, qty, round(total, 2), status, time.time())).lastrowid
    return (200 if status == "confirmed" else 202), {"ok": True, "order_id": oid, "total": round(total, 2), "status": status}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True, "service": "checkout", "release": RELEASE})
        if self.path == "/metrics":
            with LOCK:
                lat = sorted(METRICS["latency_ms"][-500:])
                return self.reply(200, dict(requests=METRICS["requests"], by_status=METRICS["by_status"],
                                            p95_ms=lat[int(0.95 * (len(lat) - 1))] if lat else 0.0, release=RELEASE))
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/checkout":
            return self.reply(404, {"error": "not found"})
        t0 = time.perf_counter(); raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            code, out = checkout(json.loads(raw))
        except (urllib.error.URLError, TimeoutError) as e:
            code, out = 504, {"ok": False, "error": "inventory unavailable"}
            log("errors", error="InventoryTimeout", message=str(e), path=self.path)
        except Exception as e:
            code, out = 500, {"ok": False, "error": "internal error"}
            frame = traceback.extract_tb(e.__traceback__)[-1]
            log("errors", error=type(e).__name__, message=str(e), path=self.path, file=os.path.basename(frame.filename),
                line=frame.lineno, function=frame.name)
        ms = (time.perf_counter() - t0) * 1000
        self.reply(code, out)
        with LOCK:
            METRICS["requests"] += 1; METRICS["by_status"][str(code)] = METRICS["by_status"].get(str(code), 0) + 1
            METRICS["latency_ms"].append(round(ms, 1))
        log("requests", method="POST", path=self.path, body=raw.decode(), status=code, ms=round(ms, 1))


if __name__ == "__main__":
    db().close()
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
