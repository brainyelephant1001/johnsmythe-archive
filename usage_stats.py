"""Private John Smythe usage statistics, using existing Supabase search records.

Disabled until USAGE_STATS_PASSWORD is configured in Render.
Read-only: no public metrics endpoint and no stored visitor identifiers.
"""
from collections import Counter
from datetime import datetime, timezone
import hmac
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from flask import Blueprint, jsonify, request, Response

usage_stats = Blueprint("usage_stats", __name__)

def _authorised():
    expected = os.getenv("USAGE_STATS_PASSWORD", "")
    provided = (request.authorization.password if request.authorization else "") or ""
    return bool(expected) and len(expected) >= 16 and hmac.compare_digest(provided, expected)

def _deny():
    return Response("Authorisation required", 401, {"WWW-Authenticate": 'Basic realm="John Smythe private statistics"', "Cache-Control": "no-store"})

def _fetch_rows():
    base = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not base or not key:
        raise RuntimeError("Persistent analytics database is not configured.")
    params = urlencode({"select": "created_at,result_count,had_source_errors", "order": "created_at.asc", "limit": "10000"})
    headers = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    req = Request(base + "/rest/v1/tester_searches?" + params, headers=headers)
    with urlopen(req, timeout=8) as response:
        return json.load(response)

@usage_stats.get("/private/usage")
def usage_dashboard():
    if not _authorised():
        return _deny()
    try:
        rows = _fetch_rows()
        if not isinstance(rows, list):
            raise ValueError("Unexpected statistics response")
        days = Counter(str(row.get("created_at", ""))[:10] for row in rows if row.get("created_at"))
        partial = sum(1 for row in rows if row.get("had_source_errors"))
        total_results = sum(int(row.get("result_count") or 0) for row in rows)
        payload = {
            "recorded_successful_searches": len(rows),
            "searches_with_source_errors": partial,
            "total_retrieved_records": total_results,
            "searches_by_utc_day": [{"date": day, "searches": count} for day, count in sorted(days.items())],
            "first_recorded": rows[0].get("created_at") if rows else None,
            "last_recorded": rows[-1].get("created_at") if rows else None,
            "coverage_note": "Counts successful searches saved to tester_searches, not unique visitors. Older or failed writes may be absent. 10,000-row API limit.",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        response = jsonify(payload)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
        response = jsonify({"error": "Statistics unavailable; verify database configuration."})
        response.headers["Cache-Control"] = "no-store"
        return response, 503
