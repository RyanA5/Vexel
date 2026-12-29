import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "vexel_vxl.db")
WALLET_PATH = os.path.join(BASE_DIR, "wallets.json")

COIN_NAME = "Vexel"
TICKER = "VXL"

MAX_SUPPLY_VXL = 32_000_000.0
BLOCK_TIME_SEC = 1800          # Base 1800s window from previous block before NextBlock connects
HALVING_BLOCKS = 28_051        # 1.6 years per era at 1800s base block time (365.25 days/yr)
MAX_HALVING_ERAS = 20          # 20 eras * 1.6 years = 32 years (emission stops at block 561,020)

INITIAL_BLOCK_REWARD_VXL = 570.39019139  # 100% standalone block reward (Era 0)
MIN_FEE_VXL = 0.01
MAX_FEE_VXL = 0.01
STATIC_PORT = 54850
SEED_NODES = "https://youth-photography-funeral-taste.trycloudflare.com"

