"""Stripe test-only adapter. Live credentials and live sessions are rejected."""
import hashlib
from urllib.parse import urlsplit

from order_store import PRICE_PENCE


class SandboxCheckout:
    def __init__(self, key, webhook_secret, origin):
        if not isinstance(key, str) or not key.startswith(("rk_test_", "sk_test_")):
            raise ValueError("A test-only Stripe key is required")
        if not isinstance(webhook_secret, str) or not webhook_secret.startswith("whsec_"):
            raise ValueError("A sandbox webhook signing secret is required")
        parsed = urlsplit(origin)
        if (parsed.scheme not in ("http", "https") or parsed.hostname not in ("127.0.0.1", "localhost")
                or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise ValueError("Only a configured local preview origin is allowed")
        from stripe import StripeClient
        self.client = StripeClient(key, max_network_retries=2)
        self.webhook_secret = webhook_secret
        self.origin = origin.rstrip("/")

    def create_session(self, attempt):
        params = {
            "mode": "payment",
            "line_items": [{"price_data": {"currency": "gbp", "unit_amount": PRICE_PENCE,
                "product_data": {"name": "John Smythe Research — TEST report"}}, "quantity": 1}],
            "metadata": {"order_id": attempt["order_id"], "quote_id": attempt["quote_id"]},
            "success_url": self.origin + "/request-report?checkout=returned",
            "cancel_url": self.origin + "/request-report?checkout=cancelled",
            "integration_identifier": "johnsmythe-sandbox-" + "".join(chr(97 + b % 26) for b in hashlib.sha256(attempt["idempotency_key"].encode()).digest()[:8]),
        }
        result = self.client.v1.checkout.sessions.create(params, options={"idempotency_key": attempt["idempotency_key"]})
        return self._validate_session(result)

    def retrieve_session(self, identifier):
        return self._validate_session(self.client.v1.checkout.sessions.retrieve(identifier))

    @staticmethod
    def _validate_session(result):
        session = result.to_dict() if hasattr(result, "to_dict") else dict(result)
        if session.get("livemode") is not False or not str(session.get("id", "")).startswith("cs_test_"):
            raise ValueError("Only sandbox Checkout Sessions are accepted")
        url = session.get("url")
        if url:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.hostname != "checkout.stripe.com" or parsed.username or parsed.password:
                raise ValueError("Invalid hosted checkout URL")
        return session

    def verify_event(self, payload, signature):
        from stripe import Webhook
        event = Webhook.construct_event(payload, signature, self.webhook_secret)
        return event.to_dict() if hasattr(event, "to_dict") else dict(event)
