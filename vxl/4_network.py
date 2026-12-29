import hashlib, json, re, secrets, sqlite3, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
cfg = import_module("1_config")
wal = import_module("2_wallet")
min_mod = import_module("3_mining")

STOREFRONT_PAGE = Path(__file__).with_name("storefront.html")
ROMEO_PAGE = Path(__file__).with_name("romeo.html")

class ContinuousHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def validate_romeo_amount(amount_text):
    if not isinstance(amount_text, str):
        raise ValueError("Enter the VXL amount as a decimal string.")
    try:
        amount = Decimal(amount_text)
    except InvalidOperation:
        raise ValueError("Enter a valid VXL amount.") from None
    maximum = Decimal(str(cfg.MAX_SUPPLY_VXL))
    if (
        not amount.is_finite()
        or amount <= 0
        or amount.as_tuple().exponent < -8
        or amount.adjusted() > maximum.adjusted()
        or amount > maximum
    ):
        raise ValueError("Amount must be positive, no greater than the VXL supply, and use no more than 8 decimal places.")
    return format(amount, "f")


def create_romeo_invoice(db_lock, amount_text):
    amount = validate_romeo_amount(amount_text)
    invoice_id = secrets.token_urlsafe(16)
    created_at = int(time.time())
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH)
        try:
            conn.execute(
                "INSERT INTO romeo_invoices (invoice_id, mode, amount_vxl, status, created_at) "
                "VALUES (?, 'test', ?, 'pending', ?)",
                (invoice_id, amount, created_at),
            )
            conn.commit()
        finally:
            conn.close()
    return {
        "invoice_id": invoice_id,
        "mode": "test",
        "amount_vxl": amount,
        "status": "pending",
        "created_at": created_at,
    }


def get_romeo_invoice(db_lock, invoice_id):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH)
        try:
            row = conn.execute(
                "SELECT invoice_id, mode, amount_vxl, status, created_at "
                "FROM romeo_invoices WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()
        finally:
            conn.close()
    if row is None:
        return None
    return {
        "invoice_id": row[0],
        "mode": row[1],
        "amount_vxl": row[2],
        "status": row[3],
        "created_at": row[4],
    }


def simulate_romeo_payment(db_lock, invoice_id):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH)
        try:
            conn.execute(
                "UPDATE romeo_invoices SET status = 'paid' "
                "WHERE invoice_id = ? AND mode = 'test' AND status = 'pending'",
                (invoice_id,),
            )
            conn.commit()
            row = conn.execute(
                "SELECT invoice_id, mode, amount_vxl, status, created_at "
                "FROM romeo_invoices WHERE invoice_id = ?",
                (invoice_id,),
            ).fetchone()
        finally:
            conn.close()
    if row is None:
        return None
    return {
        "invoice_id": row[0],
        "mode": row[1],
        "amount_vxl": row[2],
        "status": row[3],
        "created_at": row[4],
    }


def init_ledger(wallets, db_lock):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("CREATE TABLE IF NOT EXISTS blocks (height INTEGER PRIMARY KEY, prev_hash TEXT, block_hash TEXT, nonce INTEGER, timestamp INTEGER, validator TEXT, reward_vxl REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS balances (address TEXT PRIMARY KEY, balance_vxl REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS minute_payouts (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp INTEGER, address TEXT, amount_vxl REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS active_miners (address TEXT PRIMARY KEY, last_seen INTEGER)")
        conn.execute("CREATE TABLE IF NOT EXISTS tx_log (tx_id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, amount_vxl REAL, fee_vxl REAL, timestamp INTEGER, sig TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS romeo_invoices (invoice_id TEXT PRIMARY KEY, mode TEXT NOT NULL, amount_vxl TEXT NOT NULL, status TEXT NOT NULL, created_at INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0] == 0:
            ts = int(time.time())
            gh = hashlib.sha256(f"0:GENESIS:{ts}".encode()).hexdigest()
            va = wallets["validator"]["address"]
            conn.execute("INSERT INTO blocks VALUES (0, ?, ?, 0, ?, ?, 0.0)", ("0"*64, gh, ts, va))
            conn.execute("INSERT INTO balances VALUES (?, 0.0)", (va,))
        min_mod.verify_and_purge(conn)
        conn.commit(); conn.close()

def get_state(db_lock):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH)
        min_mod.verify_and_purge(conn)
        conn.commit()
        h, bh, ts = conn.execute("SELECT height, block_hash, timestamp FROM blocks ORDER BY height DESC LIMIT 1").fetchone()
        circ = round(conn.execute("SELECT COALESCE(SUM(balance_vxl), 0.0) FROM balances").fetchone()[0], 8)
        conn.close()
    return {"coin": cfg.COIN_NAME, "ticker": cfg.TICKER, "port": cfg.STATIC_PORT, "min_fee_vxl": cfg.MIN_FEE_VXL, "pre_mine": 0, "halving_blocks": cfg.HALVING_BLOCKS, "block_time_sec": cfg.BLOCK_TIME_SEC, "height": h, "latest_hash": bh, "last_timestamp": ts, "circulating_vxl": circ, "wallets": wal.get_balances()}


def create_server(db_lock, host="127.0.0.1", port=None):
    class LocalHandler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send_json(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.client_address[0] != "127.0.0.1":
                self.send_response(403); self.end_headers(); return
            path = urlsplit(self.path).path
            page = STOREFRONT_PAGE if path == "/" else ROMEO_PAGE if path == "/checkout" else None
            if page is not None:
                if not page.is_file():
                    self.send_json(500, {"error": "Romeo storefront asset is missing."})
                    return
                body = page.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.startswith("/checkin/"):
                addr = path.split("/checkin/", 1)[1].strip()
                w = wal.load_wallets()
                if addr in {v["address"] for v in w.values()}:
                    with db_lock:
                        conn = sqlite3.connect(cfg.DB_PATH)
                        conn.execute("INSERT INTO active_miners VALUES (?, ?) ON CONFLICT(address) DO UPDATE SET last_seen = excluded.last_seen", (addr, int(time.time())))
                        conn.commit(); conn.close()
            invoice_match = re.fullmatch(r"/api/romeo/invoices/([A-Za-z0-9_-]+)", path)
            if invoice_match:
                invoice = get_romeo_invoice(db_lock, invoice_match.group(1))
                if invoice is None:
                    self.send_json(404, {"error": "Invoice not found."})
                else:
                    self.send_json(200, invoice)
                return
            self.send_json(200, get_state(db_lock))

        def do_POST(self):
            if self.client_address[0] != "127.0.0.1":
                self.send_json(403, {"error": "Local requests only."})
                return
            path = urlsplit(self.path).path
            if path == "/api/romeo/invoices":
                try:
                    content_length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    self.send_json(400, {"error": "Invalid content length."})
                    return
                if content_length <= 0:
                    self.send_json(400, {"error": "Request body is required."})
                    return
                if content_length > 4096:
                    self.send_json(413, {"error": "Request body must be between 1 and 4096 bytes."})
                    return
                try:
                    payload = json.loads(self.rfile.read(content_length))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    self.send_json(400, {"error": "Request body must be valid JSON."})
                    return
                if not isinstance(payload, dict):
                    self.send_json(400, {"error": "Request body must be a JSON object."})
                    return
                if payload.get("mode") == "live":
                    self.send_json(409, {"error": "Live VXL payments are unavailable until the VXL chain supports confirmed transactions."})
                    return
                if payload.get("mode") != "test":
                    self.send_json(400, {"error": "Mode must be 'test'."})
                    return
                try:
                    invoice = create_romeo_invoice(db_lock, payload.get("amount_vxl"))
                except ValueError as exc:
                    self.send_json(400, {"error": str(exc)})
                    return
                self.send_json(201, invoice)
                return

            simulate_match = re.fullmatch(r"/api/romeo/invoices/([A-Za-z0-9_-]+)/simulate", path)
            if simulate_match:
                invoice = simulate_romeo_payment(db_lock, simulate_match.group(1))
                if invoice is None:
                    self.send_json(404, {"error": "Invoice not found."})
                else:
                    self.send_json(200, invoice)
                return
            self.send_json(404, {"error": "Not found."})

    return ContinuousHTTPServer((host, cfg.STATIC_PORT if port is None else port), LocalHandler)


def start_server(db_lock):
    create_server(db_lock).serve_forever()
