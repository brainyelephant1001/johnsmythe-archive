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


class _ArticleText(HTMLParser):
    """Extract coherent article blocks rather than flattening the navigation."""
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "button", "form", "svg"}
    BLOCKS = {"p", "h1", "h2", "h3"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skipped = []
        self.block_depth = 0
        self.current = []
        self.blocks = []
    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skipped.append(tag)
        if tag in self.BLOCKS and not self.skipped:
            if not self.block_depth:
                self.current = []
            self.block_depth += 1
    def handle_endtag(self, tag):
        if tag in self.BLOCKS and self.block_depth and not self.skipped:
            self.block_depth -= 1
            if not self.block_depth:
                block = re.sub(r"\s+", " ", " ".join(self.current)).strip()
                if block:
                    self.blocks.append(block[:1600])
                self.current = []
        if tag in self.SKIP and tag in self.skipped:
            self.skipped.remove(tag)
    def handle_data(self, value):
        if self.block_depth and not self.skipped:
            self.current.append(value)

ARTICLE_BOILERPLATE = (
    "skip to content", "accessibility help", "your account",
    "thank you for registering", "please refresh the page",
    "open full menu", "become an independent member",
    "want to bookmark", "subscribe to", "cookie settings",
    "go to comments", "removed from bookmarks", "bbc homepage",
)

def _article_passages(raw, query):
    parser = _ArticleText()
    parser.feed(raw.decode("utf-8", errors="replace"))
    terms = set(re.findall(r"[a-z]{5,}", query.lower())) - {
        "about", "which", "their", "these", "claim", "reportedly",
        "after", "before", "people", "source", "original",
    }
    candidates = []
    seen = set()
    for block in parser.blocks:
        if any(phrase in block.lower() for phrase in ARTICLE_BOILERPLATE):
            continue
        for fragment in re.split(r"(?<=[.!?])\s+", block):
            fragment = fragment.strip()
            if not 30 <= len(fragment) <= 1500:
                continue
            matches = terms & set(re.findall(r"[a-z]{5,}", fragment.lower()))
            if len(matches) < 2:
                continue
            key = re.sub(r"\W+", " ", fragment.lower()).strip()
            if key not in seen:
                seen.add(key)
                candidates.append((len(matches), fragment[:450]))
    candidates.sort(key=lambda item: item[0], reverse=True)
    return [fragment for _, fragment in candidates[:4]], sum(map(len, parser.blocks))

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
    passages, characters_read = _article_passages(raw, query)
    return {"url": url, "passages": passages, "characters_read": characters_read,
            "truncated": truncated,
            "assessment": ("PARTIAL PUBLISHER TEXT EXTRACT — NOT INDEPENDENTLY VERIFIED"
                           if truncated else "PUBLISHER TEXT EXTRACT — NOT INDEPENDENTLY VERIFIED")}
