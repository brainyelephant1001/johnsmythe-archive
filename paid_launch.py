"""Email-agreed reports with Stripe-hosted checkout. No card data or API keys."""
import os
from pathlib import Path
from urllib.parse import urlsplit
from flask import Blueprint, current_app, render_template_string, send_file

paid_launch = Blueprint("paid_launch", __name__)
ROOT = Path(__file__).resolve().parent


def details():
    seller = current_app.config.get("SELLER_DETAILS") or {
        "legal_name": os.getenv("JS_SELLER_LEGAL_NAME", ""),
        "business_address": os.getenv("JS_SELLER_BUSINESS_ADDRESS", ""),
        "contact_email": os.getenv("JS_SELLER_CONTACT_EMAIL", ""),
    }
    url = os.getenv("JS_REPORT_PAYMENT_LINK", "").strip()
    parsed = urlsplit(url)
    valid = (parsed.scheme == "https" and parsed.netloc == "buy.stripe.com"
             and not parsed.query and not parsed.fragment and parsed.path not in ("", "/")
             and not parsed.path.startswith("/test_"))
    ready = valid and all(seller.get(key) for key in ("legal_name", "business_address", "contact_email"))
    return seller, url if ready else ""


@paid_launch.get("/request-report")
@paid_launch.get("/report-terms")
def report_page():
    seller, payment_link = details()
    response = current_app.make_response(render_template_string(
        (ROOT / "paid-report.html").read_text(encoding="utf-8"),
        seller=seller, payment_link=payment_link))
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@paid_launch.get("/paid-report.js")
def report_script():
    return send_file(ROOT / "paid-report.js", mimetype="application/javascript")
