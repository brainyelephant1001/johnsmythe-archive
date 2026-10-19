"""Automated browser fixture: Flask requests over stdin, no network payments.

This is not a server or customer endpoint. It uses a temporary synthetic DB and
provides reviewer/test-event operations only to the parent test process.
"""
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
from server import server
from order_store import OrderStore


def main():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=root) as folder:
        db = str(Path(folder) / "browser-fixture.sqlite")
        server.config.update(TESTING=True, ORDER_PREVIEW_ENABLED=True, ORDER_PREVIEW_DB=db,
                             SANDBOX_CHECKOUT_ENABLED=False)
        client = server.test_client()
        for line in sys.stdin:
            try:
                item = json.loads(line)
                if item.get("action") == "quote":
                    result = OrderStore(db).prepare_quote(item["order_id"], item["token"], item["version"],
                        "Review UK public housing support records since 2022", (datetime.now(timezone.utc)+timedelta(days=3)).isoformat())
                    print(json.dumps({"quote":result}),flush=True)
                    continue
                response = client.open(item["path"], method=item.get("method","GET"),
                    data=item.get("body"),headers=item.get("headers",{}))
                print(json.dumps({"status":response.status_code,"headers":dict(response.headers),
                                  "body":base64.b64encode(response.data).decode()}),flush=True)
                response.close()
            except Exception as error:
                print(json.dumps({"error":type(error).__name__}),flush=True)


if __name__ == "__main__":
    main()
