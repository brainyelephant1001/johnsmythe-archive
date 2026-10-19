"""Disabled-by-default, loopback-only draft API for development review."""
from flask import Blueprint, current_app, jsonify, request
from order_store import OrderStore, OrderConflict
from sandbox_checkout import SandboxCheckout

preview = Blueprint("order_preview", __name__)


@preview.before_request
def preview_only():
    if not current_app.config.get("ORDER_PREVIEW_ENABLED") or request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"error": "Order preview unavailable"}), 404
    if not current_app.config.get("ORDER_PREVIEW_DB"):
        return jsonify({"error": "Local preview storage not configured"}), 503
    if request.content_length and request.content_length > 16000:
        return jsonify({"error": "Request too large"}), 413
    # JSON + bearer token prevents cross-site form submission. No cookie auth.
    if request.method == "POST" and not request.is_json:
        return jsonify({"error": "JSON required"}), 415


@preview.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _store():
    return OrderStore(current_app.config["ORDER_PREVIEW_DB"])


def _token():
    auth = request.headers.get("Authorization", "")
    return auth[7:] if auth.startswith("Bearer ") else ""


def _gateway():
    if not current_app.config.get("SANDBOX_CHECKOUT_ENABLED"):
        return None
    # An injected gateway is used only by automated tests, never from a request.
    if current_app.testing and current_app.config.get("SANDBOX_TEST_GATEWAY"):
        return current_app.config["SANDBOX_TEST_GATEWAY"]
    return SandboxCheckout(current_app.config.get("STRIPE_TEST_KEY"),
                           current_app.config.get("STRIPE_TEST_WEBHOOK_SECRET"),
                           current_app.config.get("ORDER_PREVIEW_ORIGIN", "http://127.0.0.1:5071"))


@preview.get("/api/order-preview/status")
def preview_status():
    return jsonify({"saved_drafts": True, "sandbox_checkout": bool(current_app.config.get("SANDBOX_CHECKOUT_ENABLED")),
                    "live_payments": False})


@preview.errorhandler(ValueError)
def invalid(error):
    return jsonify({"error": str(error)}), 409 if isinstance(error, OrderConflict) else 400


@preview.errorhandler(PermissionError)
def denied(error):
    return jsonify({"error": "Order not found or access denied"}), 404


@preview.post("/api/order-preview")
def create():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Expected request object")
    return jsonify(_store().create(data.get("question"), data.get("scope", ""), data.get("context", ""))), 201


@preview.get("/api/order-preview/<order_id>")
def get(order_id):
    return jsonify(_store().get(order_id, _token()))


@preview.post("/api/order-preview/<order_id>/changes")
def change(order_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Expected change object")
    return jsonify(_store().revise(order_id, _token(), data.get("version"), data.get("kind"),
                   data.get("details"), question=data.get("question"), scope=data.get("scope")))


@preview.post("/api/order-preview/<order_id>/checkout")
def checkout(order_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Expected checkout object")
    gateway = _gateway()
    if gateway is None:
        return jsonify({"error": "Sandbox checkout is not configured. No payment was taken."}), 503
    store = _store()
    attempt = store.reserve_checkout(order_id, _token(), data.get("version"), data.get("quote_id"), data.get("acknowledged"))
    if attempt["checkout_url"]:
        return jsonify({"url": attempt["checkout_url"], "sandbox": True})
    try:
        session = gateway.create_session(attempt)
    except Exception:
        # Never echo provider exceptions, keys, request metadata or secrets.
        return jsonify({"error": "Test checkout unavailable. Retry without changing the request."}), 502
    if session.get("livemode") is not False or not session.get("url"):
        return jsonify({"error": "Sandbox session validation failed"}), 502
    store.attach_checkout(order_id, attempt["quote_id"], session["id"], session["url"])
    return jsonify({"url": session["url"], "sandbox": True})


@preview.post("/api/order-preview/webhook")
def webhook():
    gateway = _gateway()
    if gateway is None:
        return jsonify({"error": "Sandbox checkout is not configured"}), 503
    try:
        event = gateway.verify_event(request.get_data(), request.headers.get("Stripe-Signature", ""))
    except Exception:
        return jsonify({"error": "Invalid webhook signature or payload"}), 400
    if event.get("livemode") is not False:
        return jsonify({"error": "Live events rejected"}), 400
    if event.get("type") not in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        return jsonify({"received": True, "status": "ignored"})
    identifier = ((event.get("data") or {}).get("object") or {}).get("id")
    if not isinstance(identifier, str) or not identifier.startswith("cs_test_"):
        raise ValueError("Invalid test session identifier")
    try:
        session = gateway.retrieve_session(identifier)
    except Exception:
        return jsonify({"error": "Unable to confirm test payment; retry delivery"}), 503
    return jsonify({"received": True, "status": _store().reconcile_test_payment(event, session)})
