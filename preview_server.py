"""Start a loopback-only saved-draft preview; never starts live charging."""
from pathlib import Path
import os
import json
from server import server


if __name__ == "__main__":
    server.config.update(
        ORDER_PREVIEW_ENABLED=True,
        ORDER_PREVIEW_DB=str(Path(__file__).resolve().parent / "local-preview.sqlite"),
        ORDER_PREVIEW_ORIGIN="http://127.0.0.1:5071",
    )
    # Owner-approved contact details stay out of the public repository.
    seller_file = Path(__file__).resolve().parent / "seller-private.json"
    if seller_file.is_file():
        server.config["SELLER_DETAILS"] = json.loads(seller_file.read_text(encoding="utf-8"))
    # Test credentials are read from environment only. No default or live key.
    if os.getenv("JS_ENABLE_SANDBOX_CHECKOUT") == "1":
        from sandbox_checkout import SandboxCheckout
        key, secret = os.getenv("STRIPE_TEST_KEY"), os.getenv("STRIPE_TEST_WEBHOOK_SECRET")
        SandboxCheckout(key, secret, server.config["ORDER_PREVIEW_ORIGIN"])
        server.config.update(SANDBOX_CHECKOUT_ENABLED=True, STRIPE_TEST_KEY=key,
                             STRIPE_TEST_WEBHOOK_SECRET=secret)
    print("Local draft preview: http://127.0.0.1:5071/request-report")
    server.run(host="127.0.0.1", port=5071, debug=False)
