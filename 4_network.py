import json, pathlib, re, secrets, sqlite3, time
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
cfg = import_module("1_config")
wal = import_module("2_wallet")
ledger = import_module("vxl_ledger")
STOREFRONT_PAGE = Path(__file__).with_name("public_site") / "index.html"
ROMEO_PAGE = Path(__file__).with_name("romeo.html")
class ContinuousHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
init_ledger = ledger.init_ledger
get_state = ledger.get_state
def create_server(db_lock, host="127.0.0.1", port=None):
    class LocalHandler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def send_json(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            path = urlsplit(self.path).path
            is_local = self.client_address[0] == "127.0.0.1"
            page = STOREFRONT_PAGE if path == "/" else ROMEO_PAGE if path == "/checkout" else None
            if page is not None:
                if not page.is_file(): self.send_json(500, {"error": "Missing HTML"}); return
                b = page.read_bytes(); self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
            if path in ("/download/VexelVXL.exe", "/downloads/VexelVXL.exe", "/download/VexelVXL.exe.sig", "/downloads/VexelVXL.exe.sig"):
                fn = path.split("/")[-1]
                f = Path(__file__).resolve().parent / "public_site" / "downloads" / fn
                if not f.is_file(): self.send_json(404, {"error": fn + " missing"}); return
                data = f.read_bytes()
                self.send_response(200); self.send_header("Content-Type", "application/octet-stream"); self.send_header("Content-Disposition", f"attachment; filename={fn}"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
            if path == "/download/vexel.py":
                f = Path(__file__).with_name("vexel.py")
                if not f.is_file(): self.send_json(404, {"error": "vexel.py missing"}); return
                b = f.read_bytes(); self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", "attachment; filename=vexel.py")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
            if not is_local: self.send_response(403); self.end_headers(); return
            self.send_json(200, get_state(db_lock))
        def do_POST(self):
            path = urlsplit(self.path).path
            clen = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(clen) if clen > 0 else b""
            code, resp = import_module("vxl_exchange").handle_post(path, self.client_address[0], self.headers, raw, db_lock)
            self.send_json(code, resp)
    return ContinuousHTTPServer((host, cfg.STATIC_PORT if port is None else port), LocalHandler)
def start_server(db_lock):
    create_server(db_lock).serve_forever()
