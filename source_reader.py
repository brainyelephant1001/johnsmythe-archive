"""Read bounded public HTML evidence from explicitly trusted official UK hosts.

This extracts candidate passages; it does NOT decide whether a claim is true.
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

ALLOWED_HOSTS = {
    "gov.uk", "www.gov.uk", "legislation.gov.uk", "www.legislation.gov.uk",
    "parliament.uk", "www.parliament.uk", "hansard.parliament.uk",
    "api.parliament.uk", "ons.gov.uk", "www.ons.gov.uk",
}
MAX_RESPONSE = 250_000

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.hidden = max(0, self.hidden-1)
        if tag in ("p", "h1", "h2", "h3", "li", "div"):
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def is_allowed(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in ALLOWED_HOSTS
                and p.port in (None, 443) and not p.username and not p.password)
    except ValueError:
        return False

def inspect_source(url, query, *, opener=None):
    if not is_allowed(url):
        raise ValueError("Only direct HTTPS links to approved official UK hosts are supported.")
    opener = opener or build_opener(_NoRedirect)
    with opener.open(Request(url, headers={"User-Agent": "JohnSmytheResearch/0.1"}), timeout=6) as res:
        kind = res.headers.get("Content-Type", "")
        if "text/html" not in kind:
            raise ValueError("Source is not a readable HTML page.")
        raw = res.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Source document exceeds the safe preview limit.")
    parser = _Text()
    parser.feed(raw.decode("utf-8", errors="replace"))
    text = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    terms = set(re.findall(r"[a-z]{5,}", query.lower())) - {"about", "where", "which", "would", "there", "their", "these", "claim"}
    sentences = re.split(r"(?<=[.!?])\s+", text)
    hits = [s[:450] for s in sentences if len(s) >= 30 and any(t in s.lower() for t in terms)]
    return {"url": url, "passages": hits[:4], "characters_read": len(text),
            "assessment": "CANDIDATE PASSAGES ONLY — NOT VERIFIED"}
