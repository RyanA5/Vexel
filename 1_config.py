import hashlib, json, os
from pathlib import Path
COIN_NAME = "Vexel"
NETWORK_NAME = "Vexel"
TICKER = "VXL"
NETWORK_TICKER = "VXL"
NETWORK_ID = "vexel-mainnet-v1"
PROTOCOL_VERSION = "1.5.0-fairlaunch"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VexelVXL"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "vexel_vxl.db"
WALLET_PATH = DATA_DIR / "wallets.json"
WALLETS_PATH = WALLET_PATH
BIND_HOST = "0.0.0.0"
STATIC_PORT = 54850
DEFAULT_PORT = 54850
SEED_NODES = ["127.0.0.1:54850"]
GENESIS_TIMESTAMP = 1766935320
GENESIS_VALIDATOR = "VEXEL_NETWORK_ANCHOR"
GENESIS_PREMINE_VXL = 0.0
MAX_SUPPLY_VXL = 32_000_000.0
MINING_POOL_VXL = 32_000_000.0
SALE_ALLOCATION_VXL = 0.0
BLOCK_TIME_SEC = 1800
HALVING_BLOCKS = 28_051
MAX_HALVING_ERAS = 20
INITIAL_BLOCK_REWARD_VXL = 570.39019139
MIN_FEE_VXL = 0.01
MAX_FEE_VXL = 0.01
def get_block_reward(height: int) -> float:
    if height <= 0: return 0.0
    era = (height - 1) // HALVING_BLOCKS
    return 0.0 if era >= MAX_HALVING_ERAS else round(INITIAL_BLOCK_REWARD_VXL / (2 ** era), 8)
def get_protocol_lock_hash() -> str:
    spec = {k: globals()[k.upper()] for k in ("network_id","genesis_timestamp","genesis_premine_vxl","max_supply_vxl","mining_pool_vxl","sale_allocation_vxl","block_time_sec","halving_blocks","max_halving_eras","initial_block_reward_vxl","min_fee_vxl")}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
PROTOCOL_LOCK_HASH = get_protocol_lock_hash()