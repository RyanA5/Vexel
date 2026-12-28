#!/usr/bin/env python3
"""
Vexel (VXL) - Lightweight Open-Source Node, Wallet & Miner
License: MIT (Open Source)
"""
import hashlib, hmac, json, os, secrets, sqlite3, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# === NETWORK & CONSENSUS SETTINGS ===
COIN_NAME = "Vexel"
TICKER = "VXL"
VERSION = "1.0.0"

MAX_SUPPLY_VXL = 32_000_000.0
BLOCK_TIME_SEC = 1800
HALVING_BLOCKS = 28_051
MAX_HALVING_ERAS = 20
INITIAL_BLOCK_REWARD_VXL = 570.39019139
MIN_FEE_VXL = 0.01

BIND_HOST = "127.0.0.1"
STATIC_PORT = 54850

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "vxl_data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = str(DATA_DIR / "vexel_vxl.db")
WALLET_PATH = str(DATA_DIR / "wallets.json")

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    res = ""
    while n > 0:
        n, r = divmod(n, 58)
        res = B58[r] + res
    return "1" * (len(b) - len(b.lstrip(b"\x00"))) + res

def create_address(label: str) -> dict:
    priv = secrets.token_bytes(32)
    pub = hashlib.sha256(b"VXL_PUB:" + priv).digest()
    payload = b"\x46" + hashlib.sha256(pub).digest()[:20]
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return {
        "label": label,
        "address": "vx" + b58encode(payload + chk),
        "public_key": pub.hex(),
        "private_key": priv.hex(),
    }

def load_wallets() -> dict:
    if os.path.exists(WALLET_PATH):
        with open(WALLET_PATH, "r", encoding="utf-8") as f:
            w = json.load(f)
        if "validator" not in w:
            w["validator"] = create_address("validator")
            save_wallets(w)
        return w
    w = {"validator": create_address("validator")}
    save_wallets(w)
    return w

def save_wallets(w: dict) -> None:
    with open(WALLET_PATH, "w", encoding="utf-8") as f:
        json.dump(w, f, indent=2)
    try:
        os.chmod(WALLET_PATH, 0o600)
    except Exception:
        pass

def get_era(height: int) -> int:
    return 0 if height <= 0 else (height - 1) // HALVING_BLOCKS

def get_block_reward(height: int) -> float:
    era = get_era(height)
    if height <= 0 or era >= MAX_HALVING_ERAS:
        return 0.0
    return round(INITIAL_BLOCK_REWARD_VXL / (2 ** era), 8)

def hash_block(height: int, prev_hash: str, nonce: int, ts: int, validator: str, reward: float) -> str:
    payload = f"{height}:{prev_hash}:{nonce}:{ts}:{validator}:{reward:.8f}"
    return hashlib.sha256(payload.encode()).hexdigest()

def verify_and_rebuild(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT height, prev_hash, block_hash, nonce, timestamp, validator, reward_vxl FROM blocks ORDER BY height ASC").fetchall()
    if not rows:
        return
    invalid_from = None
    expected_prev = "0" * 64
    for idx, (h, prev_h, bh, nonce, ts, val, rew) in enumerate(rows):
        if h != idx or prev_h != expected_prev:
            invalid_from = h; break
        if h == 0:
            exp_h = hashlib.sha256(f"0:VEXEL_GENESIS:{ts}".encode()).hexdigest()
            if bh != exp_h or round(rew, 8) != 0.0:
                invalid_from = h; break
        else:
            exp_r = get_block_reward(h)
            exp_h = hash_block(h, prev_h, nonce, ts, val, exp_r)
            if bh != exp_h or round(rew, 8) != exp_r:
                invalid_from = h; break
        expected_prev = bh

    if invalid_from is not None:
        conn.execute("DELETE FROM blocks WHERE height >= ?", (invalid_from,))

    bals = {}
    for val, rew in conn.execute("SELECT validator, reward_vxl FROM blocks WHERE height > 0").fetchall():
        bals[val] = round(bals.get(val, 0.0) + rew, 8)
    for sender, recip, amt, fee in conn.execute("SELECT sender, recipient, amount_vxl, fee_vxl FROM tx_log").fetchall():
        bals[sender] = round(bals.get(sender, 0.0) - (amt + fee), 8)
        bals[recip] = round(bals.get(recip, 0.0) + amt, 8)
    for (addr,) in conn.execute("SELECT address FROM balances").fetchall():
        bals.setdefault(addr, 0.0)

    conn.execute("DELETE FROM balances")
    for addr, bal in bals.items():
        conn.execute("INSERT INTO balances (address, balance_vxl) VALUES (?, ?)", (addr, max(0.0, round(bal, 8))))

def init_ledger(wallets: dict, db_lock: threading.Lock) -> None:
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS blocks (height INTEGER PRIMARY KEY, prev_hash TEXT, block_hash TEXT, nonce INTEGER, timestamp INTEGER, validator TEXT, reward_vxl REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS balances (address TEXT PRIMARY KEY, balance_vxl REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS tx_log (tx_id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, amount_vxl REAL, fee_vxl REAL, timestamp INTEGER, sig TEXT)")
        if conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0] == 0:
            ts = int(time.time())
            gh = hashlib.sha256(f"0:VEXEL_GENESIS:{ts}".encode()).hexdigest()
            va = wallets["validator"]["address"]
            conn.execute("INSERT INTO blocks VALUES (0, ?, ?, 0, ?, ?, 0.0)", ("0" * 64, gh, ts, va))
            conn.execute("INSERT INTO balances VALUES (?, 0.0)", (va,))
        verify_and_rebuild(conn)
        conn.commit()
        conn.close()

def get_state(db_lock: threading.Lock) -> dict:
    w = load_wallets()
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        verify_and_rebuild(conn)
        conn.commit()
        h, bh, ts = conn.execute("SELECT height, block_hash, timestamp FROM blocks ORDER BY height DESC LIMIT 1").fetchone()
        circ = round(conn.execute("SELECT COALESCE(SUM(balance_vxl), 0.0) FROM balances").fetchone()[0], 8)
        bals = dict(conn.execute("SELECT address, balance_vxl FROM balances").fetchall())
        conn.close()
    return {
        "coin": COIN_NAME,
        "ticker": TICKER,
        "version": VERSION,
        "port": STATIC_PORT,
        "min_fee_vxl": MIN_FEE_VXL,
        "pre_mine": 0,
        "height": h,
        "latest_hash": bh,
        "last_timestamp": ts,
        "circulating_vxl": circ,
        "wallets": {k: {"address": v["address"], "balance_vxl": round(bals.get(v["address"], 0.0), 8)} for k, v in w.items()},
    }

def mine_forever(validator_addr: str, db_lock: threading.Lock) -> None:
    while True:
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            row = conn.execute("SELECT height, block_hash, timestamp FROM blocks ORDER BY height DESC LIMIT 1").fetchone()
            conn.close()
        if not row:
            time.sleep(1); continue
        last_h, prev_h, last_ts = row
        next_h = last_h + 1
        reward = get_block_reward(next_h)
        if reward <= 0.0:
            time.sleep(10); continue
        now = int(time.time())
        if now < last_ts + BLOCK_TIME_SEC:
            time.sleep(min(1.0, (last_ts + BLOCK_TIME_SEC) - now)); continue
        nonce, ts = 0, int(time.time())
        while True:
            bh = hash_block(next_h, prev_h, nonce, ts, validator_addr, reward)
            if bh.startswith("0000"):
                break
            nonce += 1
            if nonce % 50_000 == 0:
                ts = int(time.time())
        with db_lock:
            conn = sqlite3.connect(DB_PATH)
            if conn.execute("SELECT MAX(height) FROM blocks").fetchone()[0] == last_h:
                conn.execute("INSERT INTO blocks VALUES (?, ?, ?, ?, ?, ?, ?)", (next_h, prev_h, bh, nonce, ts, validator_addr, reward))
                conn.execute("INSERT INTO balances VALUES (?, ?) ON CONFLICT(address) DO UPDATE SET balance_vxl = ROUND(balance_vxl + excluded.balance_vxl, 8)", (validator_addr, reward))
                conn.commit()
            conn.close()
        time.sleep(0.5)

class ContinuousHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

def start_node() -> None:
    db_lock = threading.Lock()
    wallets = load_wallets()
    init_ledger(wallets, db_lock)
    print(f"=== {COIN_NAME} ({TICKER}) v{VERSION} | http://{BIND_HOST}:{STATIC_PORT} ===")
    print("Validator:", wallets["validator"]["address"])
    threading.Thread(target=mine_forever, args=(wallets["validator"]["address"], db_lock), daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            if self.client_address[0] != "127.0.0.1":
                self.send_response(403); self.end_headers(); return
            data = json.dumps(get_state(db_lock), indent=2).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

    ContinuousHTTPServer((BIND_HOST, STATIC_PORT), Handler).serve_forever()

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "new" and len(sys.argv) > 2:
        w = load_wallets()
        w[sys.argv[2]] = create_address(sys.argv[2])
        save_wallets(w)
        print("Created:", sys.argv[2], w[sys.argv[2]]["address"])
    elif cmd == "status":
        print(json.dumps(get_state(threading.Lock()), indent=2))
    else:
        start_node()
