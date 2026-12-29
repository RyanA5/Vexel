import importlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing


class RomeoCheckoutTests(unittest.TestCase):
    def setUp(self):
        self.config = importlib.import_module("1_config")
        self.network = importlib.import_module("4_network")
        self.original_db_path = self.config.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config.DB_PATH = os.path.join(self.temp_dir.name, "romeo-test.db")
        self.db_lock = threading.Lock()
        self.network.init_ledger({"validator": {"address": "test-validator"}}, self.db_lock)
        self.server = self.network.create_server(self.db_lock, port=0)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        self.config.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def request_json(self, path, method="GET", payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method=method,
        )
        try:
            response = urllib.request.urlopen(request)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def test_storefront_and_local_checkout_pages_are_served(self):
        with urllib.request.urlopen(self.base_url + "/") as response:
            storefront = response.read().decode()
        self.assertIn("Romeo Holdings", storefront)
        self.assertIn("Request to buy VXL", storefront)
        self.assertIn("Pay with VXL", storefront)
        self.assertIn("TEST MODE ONLY", storefront)

        with urllib.request.urlopen(self.base_url + "/checkout") as response:
            checkout = response.read().decode()
        self.assertIn("Live mode — unavailable", checkout)

    def test_test_invoice_can_be_simulated_and_retrieved(self):
        status, invoice = self.request_json(
            "/api/romeo/invoices",
            method="POST",
            payload={"mode": "test", "amount_vxl": "1.25"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(invoice["status"], "pending")
        self.assertEqual(invoice["mode"], "test")

        status, paid_invoice = self.request_json(
            f"/api/romeo/invoices/{invoice['invoice_id']}/simulate",
            method="POST",
        )
        self.assertEqual(status, 200)
        self.assertEqual(paid_invoice["status"], "paid")

        status, retrieved_invoice = self.request_json(
            f"/api/romeo/invoices/{invoice['invoice_id']}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(retrieved_invoice["status"], "paid")

    def test_live_invoice_is_rejected_without_creating_record(self):
        status, error = self.request_json(
            "/api/romeo/invoices",
            method="POST",
            payload={"mode": "live", "amount_vxl": "1"},
        )
        self.assertEqual(status, 409)
        self.assertIn("unavailable", error["error"])
        with closing(sqlite3.connect(self.config.DB_PATH)) as conn:
            invoice_count = conn.execute("SELECT COUNT(*) FROM romeo_invoices").fetchone()[0]
        self.assertEqual(invoice_count, 0)

    def test_invalid_amount_is_rejected(self):
        for amount in ("0", "-1", "0.000000001", "NaN", "1e1000000000"):
            with self.subTest(amount=amount):
                status, error = self.request_json(
                    "/api/romeo/invoices",
                    method="POST",
                    payload={"mode": "test", "amount_vxl": amount},
                )
                self.assertEqual(status, 400)
                self.assertIn("amount", error["error"].lower())


if __name__ == "__main__":
    unittest.main()
