from verify_startup import enforce_binary_signature

enforce_binary_signature()

import threading
from importlib import import_module

cfg = import_module("1_config")
wal = import_module("2_wallet")
min_mod = import_module("3_mining")
ledger = import_module("vxl_ledger")


def show_wallets():
    for label, wallet in wal.get_balances().items():
        print(f"{label}: {wallet['address']} - {wallet['balance_vxl']:.8f} VXL")


def show_status(db_lock):
    state = ledger.get_state(db_lock)
    print(f"Node: {state['coin']} ({state['ticker']}) - local-only")
    print(f"Block height: {state['height']}")
    print(f"Circulating balance: {state['circulating_vxl']:.8f} VXL")
    print(f"Latest block: {state['latest_hash']}")
    print("This node's balances are not shared with other users.")


def run_console():
    db_lock = threading.Lock()
    wallets = wal.load_wallets()
    ledger.init_ledger(wallets, db_lock)
    validator_address = wallets["validator"]["address"]
    threading.Thread(
        target=min_mod.mine_forever,
        args=(validator_address, db_lock),
        name="VXL local miner",
        daemon=True,
    ).start()

    print(f"=== {cfg.COIN_NAME} ({cfg.TICKER}) local miner ===")
    print(f"Validator wallet: {validator_address}")
    print("Mining starts in the background while this window is open.")
    print("This is an isolated local chain; balances are not transferable.")
    print("Type 'help' to see commands.")

    while True:
        try:
            command = input("VXL> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nMiner stopped.")
            return

        if command in ("help", "?"):
            print("Commands: help, status, wallets, balance, exit")
        elif command == "status":
            show_status(db_lock)
        elif command in ("wallets", "balance"):
            show_wallets()
        elif command in ("exit", "quit"):
            print("Miner stopped.")
            return
        elif command:
            print("Unknown command. Type 'help' for available commands.")


if __name__ == "__main__":
    run_console()
