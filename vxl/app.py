import threading
import time
import logging
from pathlib import Path
import webview
import start  # Runs your Ed25519 signature check when frozen
import vxl_config as cfg
import vxl_wallet as wal
import vxl_mining as min_mod
import vxl_network as net

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "vxl_data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(DATA_DIR / "vexel_app.log"),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

def resilient_worker(name, target_fn, args):
    """Automatically restarts background services if an error occurs."""
    while True:
        try:
            logging.info(f"Starting {name}...")
            target_fn(*args)
        except Exception as e:
            logging.error(f"{name} crashed: {e}. Restarting in 3 seconds...")
            time.sleep(3)

def main():
    db_lock = threading.Lock()
    wallets = wal.load_wallets()
    net.init_ledger(wallets, db_lock)

    threading.Thread(
        target=resilient_worker,
        args=("Miner", min_mod.mine_forever, (wallets["validator"]["address"], db_lock)),
        daemon=True,
    ).start()

    threading.Thread(
        target=resilient_worker,
        args=("NetworkServer", net.start_server, (db_lock,)),
        daemon=True,
    ).start()

    time.sleep(0.8)
    webview.create_window(
        "Romeo | VXL Store",
        f"http://127.0.0.1:{cfg.STATIC_PORT}",
        width=920,
        height=680,
    )
    webview.start()

if __name__ == "__main__":
    main()
