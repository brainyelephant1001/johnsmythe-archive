"""Local prototype order storage. No payment, publishing or report delivery.

Use a durable managed store before hosting on an ephemeral filesystem. Access
tokens are stored hashed, and updates require the current request version.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import secrets
import sqlite3
from uuid import uuid4

PRICE_PENCE = 999


class OrderConflict(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _field(value, label, maximum, required=False):
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()):
        raise ValueError(f"Invalid {label}")
    return value.strip()


class OrderStore:
    def __init__(self, path):
        self.path = str(path)
        with self._transaction() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY, token_hash TEXT NOT NULL,
                    version INTEGER NOT NULL, request_json TEXT NOT NULL,
                    quote_json TEXT, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS order_history (
                    order_id TEXT NOT NULL REFERENCES orders(id),
                    version INTEGER NOT NULL, event_json TEXT NOT NULL,
                    PRIMARY KEY (order_id, version));
                CREATE TABLE IF NOT EXISTS quote_archive (
                    id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
                    quote_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS checkout_attempts (
                    order_id TEXT PRIMARY KEY REFERENCES orders(id),
                    quote_id TEXT NOT NULL, request_version INTEGER NOT NULL,
                    idempotency_key TEXT NOT NULL, session_id TEXT UNIQUE,
                    checkout_url TEXT, payment_status TEXT NOT NULL, created_at TEXT);
                CREATE TABLE IF NOT EXISTS payment_events (
                    event_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, received_at TEXT NOT NULL);
            ''')
            columns = {row[1] for row in db.execute("PRAGMA table_info(checkout_attempts)")}
            if "created_at" not in columns:
                db.execute("ALTER TABLE checkout_attempts ADD COLUMN created_at TEXT")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _authorise(db, order_id, token):
        row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        digest = hashlib.sha256(str(token).encode()).hexdigest()
        if row is None or not secrets.compare_digest(row["token_hash"], digest):
            raise PermissionError("Order not found or access denied")
        return row

    @staticmethod
    def _snapshot(db, row):
        attempt = db.execute("SELECT payment_status FROM checkout_attempts WHERE order_id=?", (row["id"],)).fetchone()
        return {"id": row["id"], "version": row["version"],
                "request": json.loads(row["request_json"]),
                "quote": json.loads(row["quote_json"]) if row["quote_json"] else None,
                "price_pence": PRICE_PENCE, "currency": "gbp",
                "status": "draft_not_paid", "payments_enabled": False,
                "human_review_required": True, "report_release_allowed": False,
                "sandbox_payment_status": attempt[0] if attempt else "not_started",
                "history": [json.loads(r[0]) for r in db.execute(
                    "SELECT event_json FROM order_history WHERE order_id = ? ORDER BY version",
                    (row["id"],))]}

    def create(self, question, scope="", context=""):
        request = {"question": _field(question, "question", 500, True),
                   "scope": _field(scope, "scope", 1000),
                   "context": _field(context, "context", 3000)}
        order_id, token, at = str(uuid4()), secrets.token_urlsafe(32), _now()
        event = {"type": "created", "version": 1, "at": at, "request": request}
        with self._transaction() as db:
            db.execute("INSERT INTO orders VALUES (?, ?, 1, ?, NULL, ?)",
                       (order_id, hashlib.sha256(token.encode()).hexdigest(), json.dumps(request), at))
            db.execute("INSERT INTO order_history VALUES (?, 1, ?)", (order_id, json.dumps(event)))
        return {"order_id": order_id, "access_token": token, "version": 1}

    def get(self, order_id, token):
        with self._transaction() as db:
            return self._snapshot(db, self._authorise(db, order_id, token))

    def revise(self, order_id, token, expected_version, kind, details, *, question=None, scope=None):
        if kind not in ("correction", "addition", "our_error", "new_topic"):
            raise ValueError("Unknown change type")
        details = _field(details, "change details", 3000, True)
        with self._transaction() as db:
            row = self._authorise(db, order_id, token)
            if type(expected_version) is not int or expected_version != row["version"]:
                raise OrderConflict("Request changed; reload before saving")
            request = json.loads(row["request_json"])
            if kind != "correction" and (question is not None or scope is not None):
                raise ValueError("Only corrections can replace request fields")
            if question is not None:
                request["question"] = _field(question, "question", 500, True)
            if scope is not None:
                request["scope"] = _field(scope, "scope", 1000)
            version = row["version"] + 1
            event = {"type": kind, "details": details, "version": version,
                     "at": _now(), "request": request, "additional_charge_pence": 0,
                     "scope_review_required": kind in ("addition", "new_topic")}
            # Every change invalidates the old quote, preventing acceptance of
            # old scope/delivery promises. New topics remain separate history.
            db.execute("UPDATE orders SET version=?, request_json=?, quote_json=NULL WHERE id=?",
                       (version, json.dumps(request), order_id))
            db.execute("INSERT INTO order_history VALUES (?, ?, ?)", (order_id, version, json.dumps(event)))
            return self._snapshot(db, self._authorise(db, order_id, token))

    def prepare_quote(self, order_id, token, expected_version, agreed_scope, delivery_at):
        """Local reviewer use only; not exposed to a customer HTTP endpoint."""
        agreed_scope = _field(agreed_scope, "agreed scope", 3000, True)
        try:
            delivery = datetime.fromisoformat(delivery_at.replace("Z", "+00:00"))
            if delivery.tzinfo is None or delivery <= datetime.now(timezone.utc):
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Provide a future delivery date with timezone") from None
        with self._transaction() as db:
            row = self._authorise(db, order_id, token)
            if type(expected_version) is not int or expected_version != row["version"]:
                raise OrderConflict("Quote must match the current request version")
            quote = {"id": str(uuid4()), "request_version": row["version"], "price_pence": PRICE_PENCE,
                     "currency": "gbp", "agreed_scope": agreed_scope,
                     "delivery_at": delivery.isoformat(), "prepared_at": _now(),
                     "payment_available": False, "status": "quote_preview"}
            db.execute("UPDATE orders SET quote_json=? WHERE id=?", (json.dumps(quote), order_id))
            db.execute("INSERT INTO quote_archive VALUES (?, ?, ?)", (quote["id"], order_id, json.dumps(quote)))
            return quote

    def reserve_checkout(self, order_id, token, version, quote_id, acknowledged):
        if acknowledged is not True:
            raise ValueError("Acknowledge the test quote before continuing")
        with self._transaction() as db:
            row = self._authorise(db, order_id, token)
            quote = json.loads(row["quote_json"]) if row["quote_json"] else None
            if type(version) is not int or version != row["version"] or not quote or quote.get("id") != quote_id:
                raise OrderConflict("Request or quote changed; reload before checkout")
            if datetime.fromisoformat(quote["delivery_at"]) <= datetime.now(timezone.utc):
                raise OrderConflict("Delivery promise has expired; request a new quote")
            previous = db.execute("SELECT * FROM checkout_attempts WHERE order_id=?", (order_id,)).fetchone()
            if previous:
                if previous["quote_id"] != quote_id or previous["payment_status"] in ("sandbox_paid", "sandbox_paid_needs_scope_review"):
                    raise OrderConflict("An earlier checkout exists; review it before any further payment")
                if not previous["session_id"]:
                    created = datetime.fromisoformat(previous["created_at"]) if previous["created_at"] else None
                    if not created or (datetime.now(timezone.utc) - created).total_seconds() >= 23 * 3600:
                        raise OrderConflict("Checkout retry window expired; review the provider record before retrying")
                return dict(previous)
            key = "johnsmythe-test-" + str(uuid4())
            db.execute("INSERT INTO checkout_attempts (order_id, quote_id, request_version, idempotency_key, payment_status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
                       (order_id, quote_id, version, key, _now()))
            return dict(db.execute("SELECT * FROM checkout_attempts WHERE order_id=?", (order_id,)).fetchone())

    def attach_checkout(self, order_id, quote_id, session_id, url):
        with self._transaction() as db:
            row = db.execute("SELECT * FROM checkout_attempts WHERE order_id=?", (order_id,)).fetchone()
            if not row or row["quote_id"] != quote_id:
                raise OrderConflict("Checkout reservation not found")
            if row["session_id"] and row["session_id"] != session_id:
                raise OrderConflict("Different session already attached")
            db.execute("UPDATE checkout_attempts SET session_id=?, checkout_url=? WHERE order_id=?", (session_id, url, order_id))

    def reconcile_test_payment(self, event, session):
        """Only called after SDK signature verification and API session retrieval."""
        if event.get("livemode") is not False or session.get("livemode") is not False:
            raise ValueError("Live events are not accepted")
        if session.get("mode") != "payment" or session.get("amount_total") != PRICE_PENCE or session.get("currency") != "gbp":
            raise ValueError("Payment amount or currency does not match")
        if session.get("payment_status") != "paid":
            return "awaiting_payment"
        session_id, event_id = session.get("id"), event.get("id")
        if not isinstance(session_id, str) or not isinstance(event_id, str) or not event_id:
            raise ValueError("Missing payment identifiers")
        metadata = session.get("metadata") or {}
        with self._transaction() as db:
            attempt = db.execute("SELECT * FROM checkout_attempts WHERE session_id=?", (session_id,)).fetchone()
            if not attempt or metadata.get("order_id") != attempt["order_id"] or metadata.get("quote_id") != attempt["quote_id"]:
                raise ValueError("Unknown checkout session")
            if db.execute("SELECT 1 FROM payment_events WHERE event_id=?", (event_id,)).fetchone():
                return "duplicate"
            row = db.execute("SELECT version, quote_json FROM orders WHERE id=?", (attempt["order_id"],)).fetchone()
            quote = json.loads(row["quote_json"]) if row["quote_json"] else {}
            status = "sandbox_paid" if row["version"] == attempt["request_version"] and quote.get("id") == attempt["quote_id"] else "sandbox_paid_needs_scope_review"
            db.execute("UPDATE checkout_attempts SET payment_status=? WHERE order_id=?", (status, attempt["order_id"]))
            db.execute("INSERT INTO payment_events VALUES (?, ?, ?)", (event_id, session_id, _now()))
            return status
