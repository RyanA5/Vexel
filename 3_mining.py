import hashlib
import sqlite3
import time
from importlib import import_module

cfg = import_module("1_config")


def get_era(height: int) -> int:
    if height <= 0:
        return 0
    return (height - 1) // cfg.HALVING_BLOCKS


def get_block_reward(height: int) -> float:
    era = get_era(height)
    if height <= 0 or era >= cfg.MAX_HALVING_ERAS:
        return 0.0
    raw = round(cfg.INITIAL_BLOCK_REWARD_VXL / (2 ** era), 8)
    prior = sum(cfg.HALVING_BLOCKS * round(cfg.INITIAL_BLOCK_REWARD_VXL / (2 ** k), 8) for k in range(era)) + ((height - 1) % cfg.HALVING_BLOCKS) * raw
    return max(0.0, min(raw, round(cfg.MINING_SUPPLY_VXL - prior, 8)))


def hash_block(height: int, prev_hash: str, nonce: int, timestamp: int, validator: str, reward_vxl: float) -> str:
    payload = f"{height}:{prev_hash}:{nonce}:{timestamp}:{validator}:{reward_vxl:.8f}"
    return hashlib.sha256(payload.encode()).hexdigest()


def verify_and_purge(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT height, prev_hash, block_hash, nonce, timestamp, validator, reward_vxl "
        "FROM blocks ORDER BY height ASC"
    ).fetchall()
    if not rows:
        return

    invalid_from = None
    expected_prev = "0" * 64

    for idx, (height, prev_hash, block_hash, nonce, ts, validator, reward_vxl) in enumerate(rows):
        if height != idx or prev_hash != expected_prev:
            invalid_from = height
            break
        if height == 0:
            expected_hash = hashlib.sha256(f"0:GENESIS:{ts}".encode()).hexdigest()
            if block_hash != expected_hash or round(reward_vxl, 8) != 0.0:
                invalid_from = height
                break
        else:
            expected_reward = get_block_reward(height)
            expected_hash = hash_block(height, prev_hash, nonce, ts, validator, expected_reward)
            if block_hash != expected_hash or round(reward_vxl, 8) != expected_reward:
                invalid_from = height
                break
        expected_prev = block_hash

    if invalid_from is not None:
        conn.execute("DELETE FROM blocks WHERE height >= ?", (invalid_from,))

    valid_blocks = conn.execute("SELECT validator, reward_vxl FROM blocks WHERE height > 0").fetchall()
    rebuilt_balances = {}
    for validator, reward_vxl in valid_blocks:
        rebuilt_balances[validator] = round(rebuilt_balances.get(validator, 0.0) + reward_vxl, 8)

    txs = conn.execute("SELECT sender, recipient, amount_vxl, fee_vxl FROM tx_log").fetchall()
    for sender, recipient, amount_vxl, fee_vxl in txs:
        rebuilt_balances[sender] = round(rebuilt_balances.get(sender, 0.0) - (amount_vxl + fee_vxl), 8)
        rebuilt_balances[recipient] = round(rebuilt_balances.get(recipient, 0.0) + amount_vxl, 8)

    existing_addrs = [r[0] for r in conn.execute("SELECT address FROM balances").fetchall()]
    for addr in existing_addrs:
        rebuilt_balances.setdefault(addr, 0.0)

    conn.execute("DELETE FROM balances")
    for addr, bal in rebuilt_balances.items():
        conn.execute("INSERT INTO balances (address, balance_vxl) VALUES (?, ?)", (addr, max(0.0, round(bal, 8))))


def mine_forever(validator_address: str, db_lock) -> None:
    while True:
        with db_lock:
            conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
            row = conn.execute(
                "SELECT height, block_hash, timestamp FROM blocks ORDER BY height DESC LIMIT 1"
            ).fetchone()
            conn.close()

        if not row:
            time.sleep(1)
            continue

        last_height, prev_hash, last_ts = row
        next_height = last_height + 1
        reward = get_block_reward(next_height)
        if reward <= 0.0:
            time.sleep(10)
            continue

        target_time = last_ts + cfg.BLOCK_TIME_SEC
        now = int(time.time())
        if now < target_time:
            time.sleep(min(1.0, target_time - now))
            continue

        nonce = 0
        ts = int(time.time())
        while True:
            bh = hash_block(next_height, prev_hash, nonce, ts, validator_address, reward)
            if bh.startswith("0000"):
                break
            nonce += 1
            if nonce % 50_000 == 0:
                ts = int(time.time())

        with db_lock:
            conn = sqlite3.connect(cfg.DB_PATH, timeout=15)
            cur_height = conn.execute("SELECT MAX(height) FROM blocks").fetchone()[0]
            if cur_height == last_height:
                conn.execute(
                    "INSERT INTO blocks (height, prev_hash, block_hash, nonce, timestamp, validator, reward_vxl) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (next_height, prev_hash, bh, nonce, ts, validator_address, reward),
                )
                conn.execute(
                    "INSERT INTO balances (address, balance_vxl) VALUES (?, ?) "
                    "ON CONFLICT(address) DO UPDATE SET balance_vxl = ROUND(balance_vxl + excluded.balance_vxl, 8)",
                    (validator_address, reward),
                )
                conn.execute(
                    "INSERT INTO minute_payouts (timestamp, address, amount_vxl) VALUES (?, ?, ?)",
                    (ts, validator_address, reward),
                )
                conn.commit()
            conn.close()
        time.sleep(0.5)

def validate_coinbase(height: int, coinbase_amount: float, total_fees: float, minted_so_far: float) -> bool:
    if height == 0: return coinbase_amount == 0.0
    rem = round(cfg.MAX_SUPPLY_VXL - minted_so_far, 8)
    sub = min(cfg.get_block_reward(height), max(0.0, rem))
    return 0.0 <= round(coinbase_amount, 8) <= round(sub + total_fees, 8)