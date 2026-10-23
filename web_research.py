"""Wider-web search adapter. Requires BRAVE_SEARCH_API_KEY on Render.
Search results are leads, never proof or verified evidence.
"""
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def search_web(query, *, transport=urlopen):
    token = os.environ.get("BRAVE_SEARCH_API_KEY", "").strip()
    if not token:
        return {"configured": False, "results": [], "message": "Wider-web search is not configured yet. Add a Brave Search API key to this service."}
    url = "https://api.search.brave.com/res/v1/web/search?" + urlencode({"q": query, "count": 8, "safesearch": "moderate"})
    req = Request(url, headers={"Accept": "application/json", "X-Subscription-Token": token})
    with transport(req, timeout=8) as response:
        raw = response.read(400_001)
        if len(raw) > 400_000:
            raise ValueError("Search response too large.")
        data = json.loads(raw)
    results = []
    seen = set()
    for hit in data.get("web", {}).get("results", []):
        url = hit.get("url", "")
        if not isinstance(url, str) or not url.startswith("https://") or url in seen:
            continue
        seen.add(url)
        results.append({"url": url[:500], "title": str(hit.get("title", ""))[:180],
                        "description": str(hit.get("description", ""))[:350],
                        "source": "Wider web — unreviewed"})
    return {"configured": True, "results": results[:8], "message": "Search leads only. Article contents have not been verified."}
