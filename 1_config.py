import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.name == "nt":
    DATA_HOME = os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local"))
else:
    DATA_HOME = os.environ.get("XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share"))
SHARED_DATA = os.path.join(os.path.expanduser("~RyanW"), "AppData", "Local", "VexelVXL") if os.name == "nt" and os.path.exists(os.path.expanduser("~RyanW")) else os.path.join(DATA_HOME, "VexelVXL")
DATA_DIR = os.environ.get("VEXEL_DATA_DIR", SHARED_DATA)
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "vexel_vxl.db")
WALLET_PATH = os.path.join(DATA_DIR, "wallets.json")

COIN_NAME = "Vexel"
TICKER = "VXL"

MAX_SUPPLY_VXL = 32_000_000.0
BLOCK_TIME_SEC = 1800          # Base 1800s window from previous block before NextBlock connects
HALVING_BLOCKS = 28_051        # 1.6 years per era at 1800s base block time (365.25 days/yr)
MAX_HALVING_ERAS = 20          # 20 eras * 1.6 years = 32 years (emission stops at block 561,020)

INITIAL_BLOCK_REWARD_VXL = 392.14325658  # 100% standalone block reward (Era 0)
MIN_FEE_VXL = 0.01
MAX_FEE_VXL = 0.01
STATIC_PORT = 54850
SEED_NODES = "https://whale-logo-wright-pressure.trycloudflare.com"


BONDING_CURVE_SUPPLY_VXL = 10_000_000.0
MINING_SUPPLY_VXL = 22_000_000.0
CURVE_SLOPE_USD = 0.000002
PROTOCOL_LOCK_VERSION = 'VXL-LOCK-32M-10M-22M-V1'
