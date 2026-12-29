import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class ConsoleMinerTests(unittest.TestCase):
    def test_commands_start_local_miner_and_reuse_saved_wallet(self):
        with tempfile.TemporaryDirectory() as data_home:
            env = os.environ.copy()
            env["LOCALAPPDATA" if os.name == "nt" else "XDG_DATA_HOME"] = data_home
            command = [sys.executable, str(ROOT / "console_miner.py")]

            first = subprocess.run(
                command,
                input="help\nstatus\nwallets\nexit\n",
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )
            self.assertIn("local-only", first.stdout)
            self.assertIn("Commands: help, status, wallets, balance, exit", first.stdout)

            wallet_file = Path(data_home) / "VexelVXL" / "wallets.json"
            database_file = Path(data_home) / "VexelVXL" / "vexel_vxl.db"
            with wallet_file.open(encoding="utf-8") as file:
                first_wallet = json.load(file)["validator"]["address"]
            self.assertTrue(database_file.is_file())

            second = subprocess.run(
                [sys.executable, str(ROOT / "console_miner.py")],
                input="wallets\nexit\n",
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )
            self.assertIn(first_wallet, second.stdout)


if __name__ == "__main__":
    unittest.main()
