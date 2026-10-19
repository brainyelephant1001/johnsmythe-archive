from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock

from order_store import OrderStore
from sandbox_checkout import SandboxCheckout

SIGNING_SECRET = "whsec_synthetic_local_fixture"


def signed(payload, timestamp=None):
    timestamp = int(time.time()) if timestamp is None else timestamp
    digest = hmac.new(SIGNING_SECRET.encode(), str(timestamp).encode() + b"." + payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


class AdapterTests(unittest.TestCase):
    def test_live_or_missing_keys_and_nonlocal_origins_rejected(self):
        for key in (None, "", "sk_live_fixture", "rk_live_fixture"):
            with self.assertRaises(ValueError):
                SandboxCheckout(key, SIGNING_SECRET, "http://127.0.0.1:5071")
        for origin in ("https://evil.example", "http://localhost@evil.example", "http://localhost/path", "http://localhost?x=1"):
            with self.assertRaises(ValueError):
                SandboxCheckout("rk_test_fixture", SIGNING_SECRET, origin)

    def test_retries_keep_same_amount_and_provider_parameters(self):
        gateway = SandboxCheckout("rk_test_fixture", SIGNING_SECRET, "http://127.0.0.1:5071")
        gateway.client = Mock()
        gateway.client.v1.checkout.sessions.create.return_value = {"id":"cs_test_fixture", "livemode":False, "url":"https://checkout.stripe.com/c/pay/cs_test_fixture"}
        attempt = {"order_id":"order", "quote_id":"quote", "idempotency_key":"stable-retry-key"}
        gateway.create_session(attempt)
        gateway.create_session(attempt)
        calls = gateway.client.v1.checkout.sessions.create.call_args_list
        self.assertEqual(calls[0], calls[1])
        params = calls[0].args[0]
        self.assertEqual(params["line_items"][0]["price_data"]["unit_amount"], 999)
        self.assertNotIn("payment_method_types", params)
        self.assertNotIn("customer_creation", params)

    def test_response_url_and_mode_validated(self):
        for response in ({"id":"cs_live_fixture", "livemode":True},
                         {"id":"cs_test_fixture", "livemode":False, "url":"https://checkout.stripe.com.evil.example/x"},
                         {"id":"cs_test_fixture", "livemode":False, "url":"https://attacker@checkout.stripe.com/x"}):
            with self.assertRaises(ValueError):
                SandboxCheckout._validate_session(response)

    def test_sdk_rejects_forged_or_old_webhook_signature(self):
        gateway = SandboxCheckout("rk_test_fixture", SIGNING_SECRET, "http://localhost:5071")
        payload = json.dumps({"id":"evt_fixture", "object":"event", "livemode":False, "type":"checkout.session.completed", "data":{"object":{"id":"cs_test_fixture"}}}).encode()
        self.assertEqual(gateway.verify_event(payload, signed(payload))["id"], "evt_fixture")
        for signature in ("", "t=1,v1=forged", signed(payload, int(time.time()) - 600)):
            with self.assertRaises(Exception):
                gateway.verify_event(payload, signature)


class CheckoutFlowTests(unittest.TestCase):
    def setUp(self):
        import server
        self.app = server.server
        keys = ("TESTING", "ORDER_PREVIEW_ENABLED", "ORDER_PREVIEW_DB", "SANDBOX_CHECKOUT_ENABLED", "SANDBOX_TEST_GATEWAY")
        self.old = {key:self.app.config.get(key) for key in keys}
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.db = str(Path(self.temp.name) / "orders.sqlite")
        self.store = OrderStore(self.db)
        self.creds = self.store.create("Housing support")
        self.order_id, self.token = self.creds["order_id"], self.creds["access_token"]
        self.quote = self.store.prepare_quote(self.order_id, self.token, 1, "Review public housing records", (datetime.now(timezone.utc)+timedelta(days=3)).isoformat())
        self.gateway = SandboxCheckout("rk_test_fixture", SIGNING_SECRET, "http://127.0.0.1:5071")
        self.gateway.client = Mock()
        self.session = {"id":"cs_test_fixture", "livemode":False, "mode":"payment", "amount_total":999,
                        "currency":"gbp", "payment_status":"paid", "url":"https://checkout.stripe.com/c/pay/cs_test_fixture",
                        "metadata":{"order_id":self.order_id, "quote_id":self.quote["id"]}}
        self.gateway.client.v1.checkout.sessions.create.side_effect = lambda *a, **k:dict(self.session)
        self.gateway.client.v1.checkout.sessions.retrieve.side_effect = lambda *a, **k:dict(self.session)
        self.app.config.update(TESTING=True, ORDER_PREVIEW_ENABLED=True, ORDER_PREVIEW_DB=self.db,
                               SANDBOX_CHECKOUT_ENABLED=True, SANDBOX_TEST_GATEWAY=self.gateway)
        self.client = self.app.test_client()
        self.auth = {"Authorization":"Bearer " + self.token}
        self.path = "/api/order-preview/" + self.order_id

    def tearDown(self):
        self.app.config.update(self.old)
        assert Path(self.temp.name).resolve().is_relative_to(Path(__file__).resolve().parent)
        self.temp.cleanup()

    def checkout(self, **overrides):
        body = {"version":1, "quote_id":self.quote["id"], "acknowledged":True, "price_pence":1}
        body.update(overrides)
        return self.client.post(self.path+"/checkout", json=body, headers=self.auth)

    def webhook(self, event_id="evt_fixture", event_type="checkout.session.completed", **overrides):
        event = {"id":event_id, "object":"event", "livemode":False, "type":event_type, "data":{"object":{"id":"cs_test_fixture"}}}
        event.update(overrides)
        payload = json.dumps(event).encode()
        return self.client.post("/api/order-preview/webhook", data=payload,
                                content_type="application/json", headers={"Stripe-Signature":signed(payload)})

    def test_exact_quote_and_acknowledgement_required(self):
        self.assertEqual(self.checkout(acknowledged=False).status_code, 400)
        self.assertEqual(self.checkout(quote_id="stale").status_code, 409)
        self.assertEqual(self.checkout(version=2).status_code, 409)
        self.assertEqual(self.gateway.client.v1.checkout.sessions.create.call_count, 0)

    def test_duplicate_checkout_returns_same_session_without_new_charge(self):
        a, b = self.checkout(), self.checkout()
        self.assertEqual(a.status_code, 200)
        self.assertEqual(a.get_json(), b.get_json())
        self.assertEqual(self.gateway.client.v1.checkout.sessions.create.call_count, 1)
        self.assertEqual(self.store.get(self.order_id,self.token)["sandbox_payment_status"], "pending")

    def test_provider_timeout_retry_uses_existing_reservation(self):
        self.gateway.client.v1.checkout.sessions.create.side_effect = [TimeoutError("private-key-must-not-leak"), self.session]
        failed = self.checkout()
        self.assertEqual(failed.status_code, 502)
        self.assertNotIn(b"private-key-must-not-leak", failed.data)
        self.assertEqual(self.checkout().status_code, 200)
        calls = self.gateway.client.v1.checkout.sessions.create.call_args_list
        self.assertEqual(calls[0], calls[1])

    def test_old_timeout_cannot_create_second_session_after_idempotency_retention(self):
        self.gateway.client.v1.checkout.sessions.create.side_effect = TimeoutError()
        self.assertEqual(self.checkout().status_code, 502)
        with self.store._transaction() as db:
            db.execute("UPDATE checkout_attempts SET created_at=? WHERE order_id=?",
                       ((datetime.now(timezone.utc)-timedelta(hours=24)).isoformat(), self.order_id))
        self.assertEqual(self.checkout().status_code, 409)
        self.assertEqual(self.gateway.client.v1.checkout.sessions.create.call_count, 1)

    def test_verified_payment_is_idempotent_and_never_releases_report(self):
        self.checkout()
        self.assertEqual(self.webhook().get_json()["status"], "sandbox_paid")
        self.assertEqual(self.webhook().get_json()["status"], "duplicate")
        snapshot = self.store.get(self.order_id,self.token)
        self.assertFalse(snapshot["payments_enabled"])
        self.assertTrue(snapshot["human_review_required"])
        self.assertFalse(snapshot["report_release_allowed"])
        self.assertEqual(snapshot["status"], "draft_not_paid")
        self.assertEqual(self.checkout().status_code, 409)

    def test_completed_unpaid_waits_for_async_success(self):
        self.checkout()
        self.session["payment_status"] = "unpaid"
        self.assertEqual(self.webhook().get_json()["status"], "awaiting_payment")
        self.session["payment_status"] = "paid"
        self.assertEqual(self.webhook(event_id="evt_async",event_type="checkout.session.async_payment_succeeded").get_json()["status"], "sandbox_paid")

    def test_live_forged_wrong_amount_unknown_session_rejected(self):
        self.checkout()
        self.assertEqual(self.webhook(livemode=True).status_code, 400)
        forged = self.client.post("/api/order-preview/webhook", json={}, headers={"Stripe-Signature":"forged"})
        self.assertEqual(forged.status_code, 400)
        for key,value in (("amount_total",1), ("currency","usd"), ("id","cs_test_other")):
            original = self.session[key]; self.session[key] = value
            self.assertEqual(self.webhook().status_code, 400)
            self.session[key] = original
        self.assertEqual(self.store.get(self.order_id,self.token)["sandbox_payment_status"], "pending")

    def test_late_payment_after_correction_requires_scope_review(self):
        self.checkout()
        self.store.revise(self.order_id,self.token,1,"correction","Fix query",question="Housing support 2023")
        self.assertEqual(self.webhook().get_json()["status"], "sandbox_paid_needs_scope_review")
        self.assertEqual(self.checkout().status_code, 409)

    def test_ignored_events_and_checkout_disabled(self):
        self.assertEqual(self.webhook(event_type="customer.created").get_json()["status"], "ignored")
        self.app.config["SANDBOX_CHECKOUT_ENABLED"] = False
        self.assertEqual(self.checkout().status_code, 503)
        self.assertEqual(self.webhook().status_code, 503)


if __name__ == "__main__":
    unittest.main()
