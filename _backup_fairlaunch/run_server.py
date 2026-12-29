import threading
from importlib import import_module
lock = threading.Lock()
w = import_module("2_wallet").load_wallets()
import_module("vxl_ledger").init_ledger(w, lock)
print("Server running on http://127.0.0.1:54851", flush=True)
import_module("4_network").create_server(lock, port=54851).serve_forever()
