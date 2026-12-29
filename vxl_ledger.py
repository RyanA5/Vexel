import hashlib
import sqlite3
import time
from importlib import import_module

cfg = import_module("1_config")
wal = import_module("2_wallet")
min_mod = import_module("3_mining")


def init_ledger(wallets, db_lock):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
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
            conn.execute("INSERT INTO blocks VALUES (0, ?, ?, 0, ?, ?, 0.0)", ("0" * 64, gh, ts, va))
            conn.execute("INSERT INTO balances VALUES (?, 0.0)", (va,))
        min_mod.verify_and_purge(conn)
        conn.commit()
        conn.close()


def get_state(db_lock):
    with db_lock:
        conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
        min_mod.verify_and_purge(conn)
        conn.commit()
        height, block_hash, timestamp = conn.execute(
            "SELECT height, block_hash, timestamp FROM blocks ORDER BY height DESC LIMIT 1"
        ).fetchone()
        circulating = round(
            conn.execute("SELECT COALESCE(SUM(balance_vxl), 0.0) FROM balances").fetchone()[0],
            8,
        )
        conn.close()
    return {
        "coin": cfg.COIN_NAME,
        "ticker": cfg.TICKER,
        "port": cfg.STATIC_PORT,
        "min_fee_vxl": cfg.MIN_FEE_VXL,
        "pre_mine": 0,
        "halving_blocks": cfg.HALVING_BLOCKS,
        "block_time_sec": cfg.BLOCK_TIME_SEC,
        "height": height,
        "latest_hash": block_hash,
        "last_timestamp": timestamp,
        "circulating_vxl": circulating,
        "wallets": wal.get_balances(),
    }
