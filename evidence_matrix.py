"""Conservative evidence matrix: topical overlap is not factual corroboration."""
import re
from urllib.parse import urlsplit

STOP = {"about", "there", "their", "which", "would", "could", "should", "these", "those", "from", "with", "that", "this", "claim", "report"}

def assess_passages(claim, records):
    terms = set(re.findall(r"[a-z]{4,}", claim.lower())) - STOP
    assessed = []
    publishers = set()
    for item in records[:8]:
        url = str(item.get("url", ""))
        hostname = urlsplit(url).hostname or ""
        host = hostname.lower().removeprefix("www.")
        passages = item.get("passages", [])
        if not isinstance(passages, list):
            passages = []
        overlap = set()
        for passage in passages:
            if isinstance(passage, str):
                overlap |= terms & set(re.findall(r"[a-z]{4,}", passage.lower()))
        if passages and len(overlap) >= 2:
            status = "RELATED PASSAGES FOUND — CLAIM NOT VERIFIED"
            publishers.add(host)
        elif passages:
            status = "PASSAGES RETRIEVED — RELEVANCE NOT ESTABLISHED"
        else:
            status = "NO MATCHING PASSAGES"
        assessed.append({"url": url, "publisher": host, "status": status,
                         "matching_terms": sorted(overlap)[:8]})
    return {"sources": assessed, "publishers_with_related_text": len(publishers),
            "final_result": "INSUFFICIENT EVIDENCE — NOT VERIFIED",
            "explanation": "Matching vocabulary does not prove a claim or establish independent corroboration."}
