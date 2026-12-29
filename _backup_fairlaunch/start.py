from verify_startup import enforce_binary_signature
enforce_binary_signature()

import threading
from importlib import import_module
cfg = import_module("1_config")
wal = import_module("2_wallet")
min_mod = import_module("3_mining")
net = import_module("4_network")

if __name__ == "__main__":
    db_lock = threading.Lock()
    wallets = wal.load_wallets()
    net.init_ledger(wallets, db_lock)
    print(f"=== {cfg.COIN_NAME} ({cfg.TICKER}) Modular Node | http://127.0.0.1:{cfg.STATIC_PORT} ===")
    print("Validator:", wallets["validator"]["address"])
    threading.Thread(target=min_mod.mine_forever, args=(wallets["validator"]["address"], db_lock), daemon=True).start()
    net.start_server(db_lock)