"""inventory service (owned by another team), release v2 (API rename: qty -> quantity). Runtime degradation is read from /control/fault.json."""
import json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RELEASE = os.environ.get("RELEASE", "v1"); CONTROL = os.environ.get("CONTROL_FILE", "/control/fault.json")


def fault():
    try:
        with open(CONTROL) as f: return json.load(f)
    except Exception:
        return {}


def stock_body(sku):
    return {"sku": sku, "quantity": 7, "schema": 2}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True, "service": "inventory", "release": RELEASE})
        if self.path.startswith("/stock/"):
            f = fault()
            if f.get("mode") == "slow":
                time.sleep(float(f.get("delay_s", 2.0)))
            if f.get("mode") == "malformed":
                b = b'{"sku": "sku1", "qty":'
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                return
            return self.reply(200, stock_body(self.path.rsplit("/", 1)[1]))
        self.reply(404, {"error": "not found"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
