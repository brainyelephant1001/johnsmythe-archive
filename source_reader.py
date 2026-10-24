"""Read bounded public HTML evidence from explicitly trusted official UK hosts.

This extracts candidate passages; it does NOT decide whether a claim is true.
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
import ipaddress
import socket
from urllib.request import Request, build_opener, HTTPRedirectHandler

ALLOWED_HOSTS = {
    "gov.uk", "www.gov.uk", "legislation.gov.uk", "www.legislation.gov.uk",
    "parliament.uk", "www.parliament.uk", "hansard.parliament.uk",
    "api.parliament.uk", "ons.gov.uk", "www.ons.gov.uk",
}
MAX_RESPONSE = 250_000
MAX_ARTICLE_RESPONSE = 1_500_000  # Bounded article HTML; scripts often dominate publisher pages.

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

# Allow listed article hosts only when resolved addresses are globally routable.
# This prevents arbitrary URL input from reaching localhost or cloud metadata endpoints.
ARTICLE_HOSTS = {"www.oxfordmail.co.uk", "oxfordmail.co.uk", "www.bbc.co.uk", "www.bbc.com", "www.theguardian.com", "www.independent.co.uk"}

def is_readable_article(url):
    try:
        p = urlsplit(url)
        if p.scheme != "https" or p.hostname not in ARTICLE_HOSTS or p.username or p.password or p.port not in (None, 443):
            return False
        return all(ipaddress.ip_address(item[4][0]).is_global for item in socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM))
    except (ValueError, OSError):
        return False

def inspect_article(url, query, *, opener=None):
    if not is_readable_article(url):
        raise ValueError("This publisher is not yet supported for safe article reading.")
    opener = opener or build_opener(_NoRedirect)
    with opener.open(Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; JohnSmytheResearch/0.1)"}), timeout=6) as res:
        if "text/html" not in res.headers.get("Content-Type", ""):
            raise ValueError("Article isn't available as HTML.")
        # Never read an unbounded publisher page into memory. A large page can
        # still provide candidate text, but must be marked as partially read.
        raw = res.read(MAX_ARTICLE_RESPONSE + 1)
        truncated = len(raw) > MAX_ARTICLE_RESPONSE
        raw = raw[:MAX_ARTICLE_RESPONSE]
    parser = _Text()
    parser.feed(raw.decode("utf-8", errors="replace"))
    content = re.sub(r"\\s+", " ", " ".join(parser.parts)).strip()
    terms = set(re.findall(r"[a-z]{5,}", query.lower())) - {"about", "which", "their", "these", "claim"}
    fragments = re.split(r"(?<=[.!?])\\s+", content)
    passages = [fragment[:450] for fragment in fragments if len(fragment) > 30 and sum(term in fragment.lower() for term in terms) >= 2]
    return {"url": url, "passages": passages[:4], "characters_read": len(content),
            "truncated": truncated,
            "assessment": ("PARTIAL PUBLISHER TEXT EXTRACT — NOT INDEPENDENTLY VERIFIED"
                           if truncated else "PUBLISHER TEXT EXTRACT — NOT INDEPENDENTLY VERIFIED")}
