import hashlib
import json
import os
from pathlib import Path

NETWORK_NAME = "Vexel"
NETWORK_TICKER = "VXL"
NETWORK_ID = "vexel-mainnet-v1"
PROTOCOL_VERSION = "1.5.0-fairlaunch"

# Unified Local Data Directory
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VexelVXL"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "vexel_vxl.db"
WALLETS_PATH = DATA_DIR / "wallets.json"

# P2P & Node Settings
BIND_HOST = "0.0.0.0"
DEFAULT_PORT = 54850
SEED_NODES = [
    "127.0.0.1:54850",
]

# Genesis Anchor (Zero Pre-Mine)
GENESIS_TIMESTAMP = 1766935320
GENESIS_VALIDATOR = "VEXEL_NETWORK_ANCHOR"
GENESIS_PREMINE_VXL = 0.0

# 100% Proof-of-Work Supply & Emission Schedule
MAX_SUPPLY_VXL = 32_000_000.0
MINING_POOL_VXL = 32_000_000.0
SALE_ALLOCATION_VXL = 0.0

BLOCK_TIME_SEC = 1800          # 30-minute target block window
HALVING_BLOCKS = 28_051        # ~1.6 years per halving era
MAX_HALVING_ERAS = 20          # Eras 0..19
INITIAL_BLOCK_REWARD_VXL = 570.39019139
MIN_FEE_VXL = 0.01

def get_block_reward(height: int) -> float:
    if height <= 0:
        return 0.0
    era = (height - 1) // HALVING_BLOCKS
    if era >= MAX_HALVING_ERAS:
        return 0.0
    reward = INITIAL_BLOCK_REWARD_VXL / (2 ** era)
    return round(reward, 8)

def get_protocol_lock_hash() -> str:
    spec = {
        "network_id": NETWORK_ID,
        "genesis_timestamp": GENESIS_TIMESTAMP,
        "genesis_premine": GENESIS_PREMINE_VXL,
        "max_supply": MAX_SUPPLY_VXL,
        "mining_pool": MINING_POOL_VXL,
        "sale_allocation": SALE_ALLOCATION_VXL,
        "block_time_sec": BLOCK_TIME_SEC,
        "halving_blocks": HALVING_BLOCKS,
        "max_halving_eras": MAX_HALVING_ERAS,
        "initial_block_reward": INITIAL_BLOCK_REWARD_VXL,
        "min_fee": MIN_FEE_VXL,
    }
    encoded = json.dumps(spec, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

PROTOCOL_LOCK_HASH = get_protocol_lock_hash()
