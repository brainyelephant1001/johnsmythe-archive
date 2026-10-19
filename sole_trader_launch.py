"""Local launch worksheet. This command cannot enable payments or deploy.

Read seller and offer details from environment, never bank details, UTRs or ID.
Unknown values remain missing; the program never invents a legal identity,
price, delivery promise, tax registration or payment verification status.
"""
import json
import os


def launch_worksheet(environ=None):
    values = os.environ if environ is None else environ
    fields = {
        "legal_name": "JS_SELLER_LEGAL_NAME",
        "business_address": "JS_SELLER_BUSINESS_ADDRESS",
        "contact_email": "JS_SELLER_CONTACT_EMAIL",
        "total_price_gbp": "JS_REPORT_TOTAL_PRICE_GBP",
        "delivery_promise": "JS_REPORT_DELIVERY_PROMISE",
    }
    seller = {key: str(values.get(env, "")).strip() for key, env in fields.items()}
    missing = [key for key, value in seller.items() if not value]
    # Monetary amounts must be explicit positive GBP amounts, not floats.
    from decimal import Decimal, InvalidOperation
    amount = seller["total_price_gbp"]
    if amount:
        try:
            price = Decimal(amount)
            if not price.is_finite() or price <= 0 or price != price.quantize(Decimal("0.01")):
                raise ValueError("Invalid price")
        except (InvalidOperation, ValueError):
            missing.append("valid_total_price_gbp")
    return {
        "trading_name": "John Smythe Research",
        "legal_structure": "sole_trader",
        "seller_and_offer": seller,
        "missing_details": missing,
        "charging_enabled": False,
        "status": "preparation_only",
        "launch_work_remaining": [
            "Confirm seller and offer details with owner",
            "Complete live Stripe sole-trader identity and bank verification",
            "Confirm bank account terms permit business use",
            "Finalise and review cancellation, correction and privacy information",
            "Implement durable orders and secure customer access",
            "Test checkout and signed payment webhook reconciliation",
            "Verify source evidence and review a complete sample paid report",
            "Owner reviews the final service before live deployment",
        ],
        "included_corrections": [
            "Typos, name/date corrections and reasonable clarifications",
            "Relevant additions within agreed scope",
            "Our errors corrected free without using the customer's allowance",
            "Different investigations quoted separately, with no automatic charge",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(launch_worksheet(), indent=2, ensure_ascii=False))
