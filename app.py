from importlib import import_module
import_module('vxl_curve').assert_protocol_lock()
import threading
import time
import logging
from pathlib import Path
import webview
import start  # Runs your Ed25519 signature check when frozen
from importlib import import_module
cfg = import_module("1_config")
wal = import_module("2_wallet")
min_mod = import_module("3_mining")
net = import_module("4_network")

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

def _port_open(port):
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3): return True
    except OSError: return False

def main():
    if not _port_open(cfg.STATIC_PORT):
        db_lock = threading.Lock()
        wallets = wal.load_wallets()
        net.init_ledger(wallets, db_lock)
        threading.Thread(target=resilient_worker, args=("Miner", min_mod.mine_forever, (wallets["validator"]["address"], db_lock)), daemon=True).start()
        threading.Thread(target=resilient_worker, args=("NetworkServer", net.start_server, (db_lock,)), daemon=True).start()

    time.sleep(0.8)
    webview.create_window(
        "Romeo | VXL Store",
        f"http://127.0.0.1:{cfg.STATIC_PORT}",
        width=920,
        height=680,
    )
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.start()

if __name__ == "__main__":
    main()
