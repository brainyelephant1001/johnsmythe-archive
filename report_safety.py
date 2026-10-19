"""Conservative, offline paid-draft checks. Never authorises sale or release.

Records must come from server retrieval, not a browser-supplied report. URL
provenance is a locator check; excerpt matching is not factual verification.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from relevance import calculate_relevance

POLICY_VERSION = "paid-draft-safety-1"
PUBLISHERS = {
    "UK Parliament": {"questions-statements-api.parliament.uk"},
    "UK Parliament Hansard": {"hansard.parliament.uk"},
    "GOV.UK": {"www.gov.uk", "gov.uk"},
    "UK Legislation": {"www.legislation.gov.uk", "legislation.gov.uk"},
    "legislation.gov.uk": {"www.legislation.gov.uk", "legislation.gov.uk"},
    "Office for National Statistics": {"www.ons.gov.uk", "ons.gov.uk"},
}


def _date(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (ValueError, TypeError):
        return None


def _text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _locator(record):
    try:
        url = urlsplit(record.get("url") or "")
        host = (url.hostname or "").lower()
        # Exact host matching rejects deceptive suffixes, credentials and ports.
        valid = (url.scheme == "https" and host in PUBLISHERS.get(record.get("source"), set())
                 and not url.username and not url.password and url.port in (None, 443)
                 and url.path not in ("", "/") and not url.fragment)
        return "official_locator" if valid else "untrusted_locator"
    except (ValueError, TypeError, AttributeError):
        return "untrusted_locator"


def assess_paid_draft(question, records, claims=None, *, now=None, source_errors=None):
    """Assess server-side evidence and explicit claims without promoting trust.

    Claims are {text, evidence: [{record_id, quote}]}. IDs are generated here in
    retrieval order. A quote must contain the entire claim verbatim and occur in
    substantive source text. Even then human interpretation is always required.
    Omitted claims mean no claim inventory, never a clean report.
    """
    now = now or datetime.now(timezone.utc)
    if not isinstance(question, str) or not question.strip():
        raise ValueError("A research question is required")
    if not isinstance(records, list) or len(records) > 200 or any(not isinstance(r, dict) for r in records):
        raise ValueError("Expected at most 200 evidence records")
    if claims is not None and (not isinstance(claims, list) or len(claims) > 500):
        raise ValueError("Expected at most 500 claims")
    findings, index, reasons = [], {}, {"human_review_required"}
    if not records:
        reasons.add("no_evidence")
    if source_errors:
        reasons.add("incomplete_source_coverage")
    for number, record in enumerate(records, 1):
        identifier = f"E{number}"
        text = _text(" ".join(str(record.get(k) or "") for k in ("question", "answer", "description")))
        locator = _locator(record)
        relevance = calculate_relevance(question, record)
        warnings = []
        if locator != "official_locator":
            warnings.append("untrusted_provenance")
        if not text:
            warnings.append("no_substantive_text")
        if relevance["score"] < 35:
            warnings.append("weak_or_unknown_relevance")
        published = _date(record.get("date") or record.get("release_date"))
        if not published:
            warnings.append("publication_date_unknown")
        elif published > now:
            warnings.append("future_publication_date")
        elif (now - published).days > 365:
            warnings.append("older_source_check_currency")
        if record.get("source") in ("UK Legislation", "legislation.gov.uk"):
            warnings.append("legislation_current_status_not_checked")
        # A digest provides reproducibility, not independent authentication.
        snapshot = {k: record.get(k) for k in ("source", "url", "reference", "date", "title", "question", "answer", "description")}
        digest = sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        item = {"record_id": identifier, "url": record.get("url"), "provenance": locator,
                "content_verified": False, "snapshot_sha256": digest,
                "relevance": relevance, "warnings": warnings}
        findings.append(item)
        index[identifier] = (text, item)
        reasons.update(warnings)
    claim_results = []
    if not claims:
        reasons.add("claim_inventory_missing")
    for number, claim in enumerate(claims or [], 1):
        if not isinstance(claim, dict) or not isinstance(claim.get("text"), str) or not claim["text"].strip():
            raise ValueError("Each claim requires non-empty text")
        citations = claim.get("evidence", [])
        if not isinstance(citations, list) or any(not isinstance(c, dict) for c in citations):
            raise ValueError("Claim evidence must be a list of citations")
        matches = []
        for citation in citations:
            entry = index.get(str(citation.get("record_id")))
            quote = _text(citation.get("quote"))
            if not entry or not quote:
                continue
            source_text, assessment = entry
            if (quote in source_text and _text(claim["text"]) in quote
                    and assessment["provenance"] == "official_locator"
                    and assessment["relevance"]["score"] >= 35):
                matches.append(assessment["record_id"])
        status = "excerpt_match_needs_review" if matches else "unsupported"
        if not matches:
            reasons.add("unsupported_claims")
        claim_results.append({"claim_id": f"C{number}", "text": claim["text"],
                              "status": status, "matched_records": matches,
                              "human_review_required": True})
    return {"policy_version": POLICY_VERSION, "assessed_at": now.isoformat(),
            "status": "draft_requires_human_review", "human_review_required": True,
            "release_allowed": False, "payments_enabled": False,
            "review_reasons": sorted(reasons), "evidence": findings, "claims": claim_results,
            "limitations": ["Official URLs do not authenticate source contents.",
                            "Keyword relevance and verbatim excerpts do not establish truth or entailment.",
                            "Publication age does not establish current legal or statistical validity.",
                            "Every report sentence must be reconciled with the claim inventory by a reviewer."]}
