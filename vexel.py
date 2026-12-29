#!/usr/bin/env python3
"""
Vexel (VXL) - All-in-One Node, Interactive Ed25519 Wallet & 30-Min Miner
License: MIT (Open Source)
Requires: pip install cryptography
"""
import hashlib
import json
import os
import secrets
import sqlite3
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# === NETWORK & CONSENSUS SETTINGS ===
COIN_NAME, TICKER, VERSION = "Vexel", "VXL", "1.4.1"
RAW_CODE_URL = "https://github.com"

GENESIS_TIMESTAMP = 1766935320  # Fixed Dec 28, 2026 Genesis Anchor
GENESIS_VALIDATOR = "VEXEL_NETWORK_ANCHOR"
GENESIS_HASH = hashlib.sha256(f"0:VEXEL_GENESIS:{GENESIS_TIMESTAMP}".encode()).hexdigest()

MAX_SUPPLY_VXL = 32_000_000.0
BLOCK_TIME_SEC = 1800  # 30-minute mining structure
HALVING_BLOCKS = 28_051
MAX_HALVING_ERAS = 20
INITIAL_BLOCK_REWARD_VXL = 570.39019139
MIN_FEE_VXL = 0.01

BIND_HOST, STATIC_PORT = "0.0.0.0", 54850
SEED_NODES = "http://127.0.0.1:54850"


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


def pubkey_to_address(pub_bytes: bytes) -> str:
    payload = b"\x46" + hashlib.sha256(pub_bytes).digest()[:20]
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return "vx" + b58encode(payload + chk)


def derive_wallet(label: str, priv_bytes: bytes) -> dict:
    sk = Ed25519PrivateKey.from_private_bytes(priv_bytes)
    pub_bytes = sk.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return {
        "label": label,
        "address": pubkey_to_address(pub_bytes),
        "public_key": pub_bytes.hex(),
        "private_key": priv_bytes.hex(),
    }


def create_address(label: str) -> dict:
    return derive_wallet(label, secrets.token_bytes(32))


def load_wallets() -> dict:
    if os.path.exists(WALLET_PATH):
        with open(WALLET_PATH, "r", encoding="utf-8") as f:
            w = json.load(f)
        changed = False
        if "miner" not in w:
            w["miner"] = create_address("miner")
            changed = True
        if "_active_miner" not in w or w.get("_active_miner") not in w:
            w["_active_miner"] = "miner"
            changed = True
        if changed:
            save_wallets(w)
        return w
    w = {
        "_active_miner": "miner",
        "miner": create_address("miner"),
    }
    save_wallets(w)
    return w


def save_wallets(w: dict) -> None:
    with open(WALLET_PATH, "w", encoding="utf-8") as f:
        json.dump(w, f, indent=2)
    try:
        os.chmod(WALLET_PATH, 0o600)
    except Exception:
        pass


def get_active_miner_wallet(w: dict) -> dict:
    active_label = w.get("_active_miner", "miner")
    wallet_obj = w.get(active_label)
    if not isinstance(wallet_obj, dict):
        wallet_obj = w.get("miner")
    return wallet_obj


def get_era(height: int) -> int:
    return 0 if height <= 0 else (height - 1) // HALVING_BLOCKS


def get_block_reward(height: int) -> float:
    era = get_era(height)
    if height <= 0 or era >= MAX_HALVING_ERAS:
        return 0.0
    return round(INITIAL_BLOCK_REWARD_VXL / (2 ** era), 8)


def tx_signing_message(sender: str, recipient: str, amt: float, fee: float, ts: int) -> bytes:
    return f"{COIN_NAME}:{TICKER}:{sender}:{recipient}:{amt:.8f}:{fee:.8f}:{ts}".encode()


def verify_tx_row(
    tx_id: str, sender: str, recipient: str, amt: float, fee: float, ts: int, pub_hex: str, sig_hex: str
) -> bool:
    try:
        amt_r = round(float(amt), 8)
        fee_r = round(float(fee), 8)
        if amt_r <= 0 or fee_r < MIN_FEE_VXL:
            return False
        if not recipient.startswith("vx") or len(recipient) < 26:
            return False

        pub_bytes = bytes.fromhex(pub_hex)
        if pubkey_to_address(pub_bytes) != sender:
            return False

        msg = tx_signing_message(sender, recipient, amt_r, fee_r, int(ts))
        expected_id = hashlib.sha256(msg + sig_hex.encode()).hexdigest()
        if expected_id != tx_id:
            return False

        pk = Ed25519PublicKey.from_public_bytes(pub_bytes)
        pk.verify(bytes.fromhex(sig_hex), msg)
        return True
    except Exception:
        return False


def compute_events_root(tx_rows: list) -> str:
    if not tx_rows:
        return hashlib.sha256(b"VXL_NO_EVENTS").hexdigest()
    digests = list()
    for tx_id, sender, recipient, amt, fee, ts, pub_key, sig in tx_rows:
        canonical = (
            f"{tx_id}:{sender}:{recipient}:{float(amt):.8f}:{float(fee):.8f}:{int(ts)}:{pub_key}:{sig}"
        ).encode()
        digests.append(hashlib.sha256(canonical).hexdigest())
    joined = "|".join(sorted(digests)).encode()
    return hashlib.sha256(b"VXL_EVENTS_ROOT:" + joined).hexdigest()


def hash_block(
    height: int, prev_hash: str, events_root: str, nonce: int, ts: int, validator: str, reward: float
) -> str:
    payload = f"{height}:{prev_hash}:{events_root}:{nonce}:{ts}:{validator}:{reward:.8f}"
    return hashlib.sha256(payload.encode()).hexdigest()


def verify_and_rebuild(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT height, prev_hash, block_hash, events_root, nonce, timestamp, validator, reward_vxl "
        "FROM blocks ORDER BY height ASC"
    ).fetchall()
    if not rows:
        return

    invalid_from = None
    expected_prev = "0" * 64

    for idx, (h, prev_h, bh, ev_root, nonce, ts, val, rew) in enumerate(rows):
        if h != idx or prev_h != expected_prev:
            invalid_from = h
            break
        if h == 0:
            if (
                bh != GENESIS_HASH
                or ts != GENESIS_TIMESTAMP
                or val != GENESIS_VALIDATOR
                or round(rew, 8) != 0.0
            ):
                invalid_from = h
                break
        else:
            tx_rows = conn.execute(
                "SELECT tx_id, sender, recipient, amount_vxl, fee_vxl, timestamp, pub_key, sig "
                "FROM tx_log WHERE block_height = ?",
                (h,),
            ).fetchall()
            if any(not verify_tx_row(*tr) for tr in tx_rows):
                invalid_from = h
                break
            exp_ev_root = compute_events_root(tx_rows)
            exp_r = get_block_reward(h)
            exp_h = hash_block(h, prev_h, exp_ev_root, nonce, ts, val, exp_r)
            if (
                ev_root != exp_ev_root
                or bh != exp_h
                or not bh.startswith("0000")
                or round(rew, 8) != exp_r
            ):
                invalid_from = h
                break
        expected_prev = bh

    if invalid_from is not None:
        conn.execute("DELETE FROM blocks WHERE height >= ?", (invalid_from,))
        conn.execute("UPDATE tx_log SET block_height = -1 WHERE block_height >= ?", (invalid_from,))

    bals = dict()
    for val, rew in conn.execute("SELECT validator, reward_vxl FROM blocks WHERE height > 0").fetchall():
        bals[val] = round(bals.get(val, 0.0) + rew, 8)

    for sender, recip, amt, fee, bh_tx in conn.execute(
        "SELECT sender, recipient, amount_vxl, fee_vxl, block_height FROM tx_log"
    ).fetchall():
        bals[sender] = round(bals.get(sender, 0.0) - (amt + fee), 8)
        bals[recip] = round(bals.get(recip, 0.0) + amt, 8)
        if bh_tx > 0:
            miner_row = conn.execute("SELECT validator FROM blocks WHERE height = ?", (bh_tx,)).fetchone()
            if miner_row:
                (miner_addr,) = miner_row
                bals[miner_addr] = round(bals.get(miner_addr, 0.0) + fee, 8)

    for (addr,) in conn.execute("SELECT address FROM balances").fetchall():
        bals.setdefault(addr, 0.0)

    conn.execute("DELETE FROM balances")
    for addr, bal in bals.items():
        conn.execute(
            "INSERT INTO balances (address, balance_vxl) VALUES (?, ?)",
            (addr, max(0.0, round(bal, 8))),
        )


def init_ledger(wallets: dict, db_lock: threading.Lock) -> None:
    miner_w = get_active_miner_wallet(wallets)
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS blocks ("
            "height INTEGER PRIMARY KEY, prev_hash TEXT, block_hash TEXT, events_root TEXT, "
            "nonce INTEGER, timestamp INTEGER, validator TEXT, reward_vxl REAL)"
        )
        conn.execute("CREATE TABLE IF NOT EXISTS balances (address TEXT PRIMARY KEY, balance_vxl REAL)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS tx_log ("
            "tx_id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, "
            "amount_vxl REAL, fee_vxl REAL, timestamp INTEGER, pub_key TEXT, sig TEXT, block_height INTEGER DEFAULT -1)"
        )
        (block_count,) = conn.execute("SELECT COUNT(*) FROM blocks").fetchone()
        if block_count == 0:
            conn.execute(
                "INSERT INTO blocks VALUES (0, ?, ?, ?, 0, ?, ?, 0.0)",
                ("0" * 64, GENESIS_HASH, compute_events_root(list()), GENESIS_TIMESTAMP, GENESIS_VALIDATOR),
            )
            conn.execute("INSERT INTO balances VALUES (?, 0.0)", (miner_w.get("address"),))
        verify_and_rebuild(conn)
        conn.commit(); conn.close()
def get_balance(a):
    c=sqlite3.connect(DB_PATH); r=c.execute("SELECT COALESCE(balance_vxl,0.0) FROM balances WHERE address=?",(a,)).fetchone(); c.close()
    return round(float(r[0]) if r else 0.0, 8)
def cli():
    lk=threading.Lock(); w=load_wallets(); init_ledger(w,lk); mw=get_active_miner_wallet(w); a=mw["address"]
    print("=== Vexel (VXL) Wallet & Miner ==="+chr(10)+"Address: "+a+chr(10)+"Balance: "+f"{get_balance(a):.8f} VXL"+chr(10)+"Seed: "+SEED_NODES)
    while True:
        with lk: c=sqlite3.connect(DB_PATH); h,ph=c.execute("SELECT height,block_hash FROM blocks ORDER BY height DESC LIMIT 1").fetchone(); c.close()
        nh,rew,ev,n,ts=h+1,get_block_reward(h+1),compute_events_root([]),0,int(time.time())
        while True:
            bh=hash_block(nh,ph,ev,n,ts,a,rew)
            if bh.startswith("0000"):
                with lk:
                    c=sqlite3.connect(DB_PATH)
                    if c.execute("SELECT MAX(height) FROM blocks").fetchone()[0]==h:
                        c.execute("INSERT INTO blocks VALUES (?,?,?,?,?,?,?,?)",(nh,ph,bh,ev,n,ts,a,rew))
                        c.execute("INSERT INTO balances VALUES (?,?) ON CONFLICT(address) DO UPDATE SET balance_vxl=ROUND(balance_vxl+excluded.balance_vxl,8)",(a,rew)); c.commit()
                        print(f"[BLOCK #{nh}] +{rew} VXL -> {a}",flush=True)
                    c.close()
                break
            n+=1
            if n%50000==0: ts=int(time.time())
        time.sleep(1)
if __name__=="__main__":
    try: cli()
    except KeyboardInterrupt: pass

def validate_coinbase(height: int, coinbase_amount: float, total_fees: float, minted_so_far: float) -> bool:
    if height == 0: return coinbase_amount == 0.0
    rem = round(MAX_SUPPLY_VXL - minted_so_far, 8)
    sub = min(get_block_reward(height), max(0.0, rem))
    return 0.0 <= round(coinbase_amount, 8) <= round(sub + total_fees, 8)