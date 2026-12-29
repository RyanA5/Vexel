import hashlib, hmac, json, os, secrets, sqlite3, sys, time
from importlib import import_module
cfg = import_module("1_config")

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58encode(b):
    n = int.from_bytes(b, "big")
    res = ""
    while n > 0:
        n, r = divmod(n, 58)
        res = B58[r] + res
    return "1" * (len(b) - len(b.lstrip(b"\x00"))) + res

def create_address(label):
    priv = secrets.token_bytes(32)
    pub = hashlib.sha256(b"VXL_PUB:" + priv).digest()
    payload = b"\x23" + hashlib.sha256(pub).digest()[:20]
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return {"label": label, "address": b58encode(payload + chk), "public_key": pub.hex(), "private_key": priv.hex()}

def load_wallets():
    if os.path.exists(cfg.WALLET_PATH):
        with open(cfg.WALLET_PATH, "r") as f:
            w = json.load(f)
        w.pop("reserve", None)
        if "validator" not in w:
            w["validator"] = create_address("validator")
        save_wallets(w)
        return w
    w = {"validator": create_address("validator")}
    save_wallets(w)
    return w

def save_wallets(w):
    with open(cfg.WALLET_PATH, "w") as f: json.dump(w, f, indent=2)
    os.chmod(cfg.WALLET_PATH, 0o600)

def get_balances():
    w = load_wallets()
    conn = sqlite3.connect(cfg.DB_PATH)
    bals = dict(conn.execute("SELECT address, balance_vxl FROM balances").fetchall())
    conn.close()
    return {k: {"address": v["address"], "balance_vxl": round(bals.get(v["address"], 0.0), 8)} for k, v in w.items()}

def send_vxl(sender_label, to_addr, amount_vxl):
    w = load_wallets()
    if sender_label not in w:
        print("Unknown wallet:", sender_label); return
    s = w[sender_label]
    amt = round(float(amount_vxl), 8)
    conn = sqlite3.connect(cfg.DB_PATH)
    row = conn.execute("SELECT COALESCE(balance_vxl, 0.0) FROM balances WHERE address=?", (s["address"],)).fetchone()
    bal = row[0] if row else 0.0
    if amt <= 0 or bal < round(amt + cfg.MIN_FEE_VXL, 8):
        print("Insufficient balance"); conn.close(); return
    ts = int(time.time())
    msg = f"{s['address']}:{to_addr}:{amt}:{cfg.MIN_FEE_VXL}:{ts}".encode()
    sig = hmac.new(bytes.fromhex(s["private_key"]), msg, hashlib.sha256).hexdigest()
    txid = hashlib.sha256(msg + sig.encode()).hexdigest()
    va = w["validator"]["address"]
    conn.execute("UPDATE balances SET balance_vxl = ROUND(balance_vxl - ?, 8) WHERE address=?", (round(amt + cfg.MIN_FEE_VXL, 8), s["address"]))
    conn.execute("INSERT INTO balances (address, balance_vxl) VALUES (?, ?) ON CONFLICT(address) DO UPDATE SET balance_vxl = ROUND(balance_vxl + excluded.balance_vxl, 8)", (to_addr, amt))
    conn.execute("INSERT INTO balances (address, balance_vxl) VALUES (?, ?) ON CONFLICT(address) DO UPDATE SET balance_vxl = ROUND(balance_vxl + excluded.balance_vxl, 8)", (va, cfg.MIN_FEE_VXL))
    conn.execute("INSERT INTO tx_log VALUES (?, ?, ?, ?, ?, ?, ?)", (txid, s["address"], to_addr, amt, cfg.MIN_FEE_VXL, ts, sig))
    conn.commit(); conn.close()
    print(f"Sent {amt:.8f} VXL -> {to_addr} (Fee: {cfg.MIN_FEE_VXL} VXL) | TX: {txid[:16]}...")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "new" and len(sys.argv) > 2:
        w = load_wallets()
        w[sys.argv[2]] = create_address(sys.argv[2])
        save_wallets(w)
        print("Created:", sys.argv[2], w[sys.argv[2]]["address"])
    elif cmd == "send" and len(sys.argv) > 4:
        send_vxl(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(json.dumps(get_balances(), indent=2))
