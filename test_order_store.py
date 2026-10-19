from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from order_store import OrderStore, OrderConflict


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.path = Path(self.temp.name) / "orders.sqlite"
        self.store = OrderStore(self.path)
        self.credentials = self.store.create("Housing suprot", "Since 2022", "Public records only")
        self.id = self.credentials["order_id"]
        self.token = self.credentials["access_token"]

    def tearDown(self):
        assert Path(self.temp.name).resolve().is_relative_to(Path(__file__).resolve().parent)
        self.temp.cleanup()

    def test_persistence_and_token_not_stored_raw(self):
        restored = OrderStore(self.path).get(self.id, self.token)
        self.assertEqual(restored["request"]["question"], "Housing suprot")
        self.assertNotIn(self.token.encode(), self.path.read_bytes())
        self.assertFalse(restored["payments_enabled"])
        self.assertEqual(restored["price_pence"], 999)

    def test_cross_customer_access_denied(self):
        other = self.store.create("Another customer's request")
        for order_id, token in ((self.id, ""), (self.id, other["access_token"]), ("missing", self.token)):
            with self.assertRaises(PermissionError):
                self.store.get(order_id, token)

    def test_correction_keeps_original_and_invalidates_quote(self):
        deadline = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        quote = self.store.prepare_quote(self.id, self.token, 1, "Housing support records", deadline)
        self.assertEqual(quote["price_pence"], 999)
        self.assertFalse(quote["payment_available"])
        changed = self.store.revise(self.id, self.token, 1, "correction", "Fixed spelling", question="Housing support")
        self.assertIsNone(changed["quote"])
        self.assertEqual(changed["history"][0]["request"]["question"], "Housing suprot")
        self.assertEqual(changed["request"]["question"], "Housing support")
        self.assertEqual(changed["history"][-1]["additional_charge_pence"], 0)

    def test_stale_write_does_not_overwrite_new_information(self):
        self.store.revise(self.id, self.token, 1, "addition", "Include council records")
        with self.assertRaises(OrderConflict):
            self.store.revise(self.id, self.token, 1, "addition", "Overwrite")
        self.assertEqual(len(self.store.get(self.id, self.token)["history"]), 2)

    def test_new_topic_and_our_errors_never_charge_or_replace_scope(self):
        for version, kind in ((1, "new_topic"), (2, "our_error")):
            result = self.store.revise(self.id, self.token, version, kind, "Separate request details")
            self.assertEqual(result["request"]["question"], "Housing suprot")
            self.assertEqual(result["price_pence"], 999)
            self.assertEqual(result["history"][-1]["additional_charge_pence"], 0)

    def test_bad_input_and_unrealistic_delivery_rejected(self):
        for question in (None, "", " " * 3, "x" * 501):
            with self.assertRaises(ValueError):
                self.store.create(question)
        with self.assertRaises(ValueError):
            self.store.revise(self.id, self.token, 1, "addition", "Add", question="Replace scope")
        for deadline in ("ASAP", "2020-01-01T00:00:00+00:00", "2099-01-01", None):
            with self.assertRaises(ValueError):
                self.store.prepare_quote(self.id, self.token, 1, "Agreed scope", deadline)


class PreviewApiTests(unittest.TestCase):
    def setUp(self):
        import server
        self.app = server.server
        self.old = {key: self.app.config.get(key) for key in ("ORDER_PREVIEW_ENABLED", "ORDER_PREVIEW_DB")}
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.app.config.update(ORDER_PREVIEW_ENABLED=True, ORDER_PREVIEW_DB=str(Path(self.temp.name) / "preview.sqlite"))
        self.client = self.app.test_client()

    def tearDown(self):
        self.app.config.update(self.old)
        assert Path(self.temp.name).resolve().is_relative_to(Path(__file__).resolve().parent)
        self.temp.cleanup()

    def test_enabled_local_create_read_revise_no_price_override(self):
        response = self.client.post("/api/order-preview", json={"question": "Housing", "price_pence": 1})
        self.assertEqual(response.status_code, 201)
        creds = response.get_json()
        headers = {"Authorization": "Bearer " + creds["access_token"]}
        url = "/api/order-preview/" + creds["order_id"]
        self.assertEqual(self.client.get(url).status_code, 404)
        result = self.client.get(url, headers=headers)
        self.assertEqual(result.get_json()["price_pence"], 999)
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        change = self.client.post(url + "/changes", headers=headers,
                                  json={"version": 1, "kind": "addition", "details": "Extra source"})
        self.assertEqual(change.status_code, 200)
        self.assertFalse(change.get_json()["payments_enabled"])

    def test_disabled_or_remote_access_rejected(self):
        self.assertEqual(self.client.post("/api/order-preview", json={"question": "Housing"},
                         environ_overrides={"REMOTE_ADDR": "203.0.113.1"}).status_code, 404)
        self.app.config["ORDER_PREVIEW_ENABLED"] = False
        self.assertEqual(self.client.post("/api/order-preview", json={"question": "Housing"}).status_code, 404)

    def test_invalid_oversized_and_stale_api_requests(self):
        self.assertEqual(self.client.post("/api/order-preview", data="question=Housing").status_code, 415)
        self.assertEqual(self.client.post("/api/order-preview", json=[]).status_code, 400)
        self.assertEqual(self.client.post("/api/order-preview", json={"question": "x" * 17000}).status_code, 413)
        creds = self.client.post("/api/order-preview", json={"question": "Housing"}).get_json()
        url = "/api/order-preview/" + creds["order_id"] + "/changes"
        result = self.client.post(url, headers={"Authorization": "Bearer " + creds["access_token"]},
                                  json={"version": 5, "kind": "addition", "details": "Stale"})
        self.assertEqual(result.status_code, 409)


if __name__ == "__main__":
    unittest.main()
