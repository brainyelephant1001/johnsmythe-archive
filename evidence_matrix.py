"""Conservative evidence matrix: topical overlap is not factual corroboration."""
import re
from difflib import SequenceMatcher
from urllib.parse import urlsplit

STOP = {"about", "there", "their", "which", "would", "could", "should", "these", "those", "from", "with", "that", "this", "claim", "report"}

def qualification_flags(text):
    text = str(text).lower()
    terms = {"proposal": ("proposes", "proposed", "plans to", "intends to"), "uncertainty": ("could", "might", "subject to approval", "up to"), "attribution": ("alleged", "reportedly", "according to")}
    return sorted(label for label, phrases in terms.items() if any(phrase in text for phrase in phrases))


def _context_warnings(statement, passage):
    """Conservative warning cues; these are NOT contradiction findings."""
    a, b = statement.lower(), passage.lower()
    warnings = []
    days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    a_days = {day for day in days if re.search(r"\b" + day + r"\b", a)}
    b_days = {day for day in days if re.search(r"\b" + day + r"\b", b)}
    if a_days and b_days and not a_days.intersection(b_days):
        warnings.append("Different named days; check whether these refer to the same event.")
    single_event = any(phrase in a for phrase in ("the attack", "the strike", "on saturday", "on sunday", "on monday"))
    broad_total = any(phrase in b for phrase in (
        "over recent days", "over several days", "in attacks over",
        "across several attacks", "in multiple attacks", "in airport attacks",
        "over the past days"))
    if single_event and broad_total:
        warnings.append("Source appears to discuss multiple attacks or days.")
    return warnings


NATIONALITY_TERMS = {"saudis", "saudi", "bangladesh", "bangladeshi", "jordan", "jordanian", "palestine", "palestinian", "syria", "syrian", "sudan", "sudanese", "egypt", "egyptian"}


def _specificity_gate(statement, passage):
    """Reject loose overlap for lists of nationalities and multi-day claims."""
    a, b = statement.lower(), passage.lower()
    named = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    statement_days = {d for d in named if re.search(r"\\b" + d + r"\\b", a)}
    source_days = {d for d in named if re.search(r"\\b" + d + r"\\b", b)}
    if len(statement_days) >= 2 and not statement_days.issubset(source_days):
        return False
    claim_nationalities = set(re.findall(r"[a-z]+", a)) & NATIONALITY_TERMS
    source_nationalities = set(re.findall(r"[a-z]+", b)) & NATIONALITY_TERMS
    if len(claim_nationalities) >= 3 and len(claim_nationalities & source_nationalities) < 2:
        return False
    return True


def break_down_claim(claim, records):
    """Identify a few separate assertions and nearby extracts, not truth verdicts."""
    chunks = re.split(r"(?<=[.!?])\s+|\n+", str(claim or "").strip())
    statements = [chunk.strip() for chunk in chunks if len(chunk.split()) >= 5][:6]
    if not statements and str(claim or "").strip():
        statements = [str(claim).strip()[:400]]
    result = []
    for statement in statements:
        tokens = set(re.findall(r"[a-z]{4,}", statement.lower())) - STOP
        numbers = set(re.findall(r"\b\d{1,4}\b", statement))
        leads = []
        for record in records[:8]:
            if not isinstance(record, dict):
                continue
            url = str(record.get("url", ""))[:500]
            for passage in record.get("passages", [])[:4]:
                if not isinstance(passage, str):
                    continue
                match = tokens & set(re.findall(r"[a-z]{4,}", passage.lower()))
                # Numeric comparisons must retain their event context; only
                # flag a source passage as relevant for human examination.
                if len(match) < 3 or not _specificity_gate(statement, passage):
                    continue
                passage_numbers = set(re.findall(r"\b\d{1,4}\b", passage))
                shared_numbers = numbers & passage_numbers
                # Prefer an exact numeric match where the statement contains numbers.
                # Other numbers may refer to a different date or total: they are review
                # prompts only, NEVER evidence of a falsehood.
                warnings = _context_warnings(statement, passage)
                score = len(match) + (5 if shared_numbers else 0) - (8 * len(warnings))
                leads.append({"url": url, "excerpt": passage[:280],
                              "matching_terms": sorted(match)[:5],
                              "same_numbers": sorted(shared_numbers),
                              "context_warnings": warnings,
                              "_rank": score})
        leads.sort(key=lambda lead: lead["_rank"], reverse=True)
        distinct_leads = []
        seen_urls = set()
        for lead in leads:
            if lead["url"] in seen_urls:
                continue
            seen_urls.add(lead["url"])
            lead.pop("_rank", None)
            distinct_leads.append(lead)
            if len(distinct_leads) == 2:
                break
        if not distinct_leads:
            relation = "NO RELATED PASSAGE FOUND"
            note = "John could not find a closely related extract. This is not evidence the claim is false."
        elif all(lead.get("context_warnings") for lead in distinct_leads):
            relation = "POSSIBLE CONTEXT MISMATCH"
            note = "The closest passages may refer to different days or events. Check the originals."
        elif numbers and all(not lead.get("same_numbers") for lead in distinct_leads):
            relation = "FIGURES NOT MATCHED"
            note = "Related wording was found, but the figures in this statement were not matched."
        else:
            relation = "RELATED REPORTING FOUND"
            note = "Related wording appears in source extracts. This does not prove the statement."
        result.append({"statement": statement[:500],
                       "status": "❔ NOT ESTABLISHED",
                       "source_relation": relation,
                       "related_sources": distinct_leads,
                       "note": note})
    return result

def assess_passages(claim, records):
    terms = set(re.findall(r"[a-z]{4,}", claim.lower())) - STOP
    assessed = []
    publishers = set()
    source_domains = []
    passage_fingerprints = set()
    prior_texts = []
    near_duplicate_passages = 0
    duplicate_passages = 0
    for item in records[:8]:
        url = str(item.get("url", ""))
        hostname = urlsplit(url).hostname or ""
        host = hostname.lower().removeprefix("www.")
        source_domains.append(host)
        passages = item.get("passages", [])
        if not isinstance(passages, list):
            passages = []
        overlap = set()
        passage_trail = []
        duplicates_here = 0
        near_duplicates_here = 0
        for passage in passages:
            if not isinstance(passage, str):
                continue
            fingerprint = " ".join(re.findall(r"[a-z0-9]+", passage.lower()))
            if len(fingerprint) >= 30:
                if fingerprint in passage_fingerprints:
                    duplicates_here += 1
                    duplicate_passages += 1
                else:
                    if any(SequenceMatcher(None, fingerprint, earlier).ratio() >= 0.88 for earlier in prior_texts):
                        near_duplicates_here += 1
                        near_duplicate_passages += 1
                    passage_fingerprints.add(fingerprint)
                    prior_texts.append(fingerprint)
        for passage_index, passage in enumerate(passages):
            if isinstance(passage, str):
                matching = sorted(terms & set(re.findall(r"[a-z]{4,}", passage.lower())))
                overlap.update(matching)
                passage_trail.append({
                    "passage_number": passage_index + 1,
                    "excerpt": passage.strip(),
                    "matching_terms": matching[:8],
                    "qualification_flags": qualification_flags(passage),
                    "assessment": ("TOPICALLY RELATED — NOT PROOF" if len(matching) >= 2
                                   else "RETRIEVED TEXT — RELATION NOT ESTABLISHED"),
                    "provenance": "SUBMITTED SOURCE TEXT — AUTHENTICITY NOT VERIFIED"
                })
        if passages and len(overlap) >= 2:
            status = "RELATED PASSAGES FOUND — CLAIM NOT VERIFIED"
            publishers.add(host)
        elif passages:
            status = "PASSAGES RETRIEVED — RELEVANCE NOT ESTABLISHED"
        else:
            status = "NO MATCHING PASSAGES"
        source_flags = set().union(*(set(qualification_flags(p)) for p in passages if isinstance(p, str)))
        missing_flags = sorted(source_flags - set(qualification_flags(claim)))
        assessed.append({"url": url, "publisher": host, "status": status,
                         "possible_omitted_qualifications": missing_flags,
                         "matching_terms": sorted(overlap)[:8],
                         "passage_trail": passage_trail,
                         "duplicate_passages": duplicates_here,
                         "possible_reworded_duplicates": near_duplicates_here})
    return {"claim_checks": break_down_claim(claim, records), "sources": assessed,
            "passage_trail_limitations": "Excerpts are supplied by the caller. This endpoint does not fetch or authenticate the cited webpage, confirm complete context, or determine whether a passage supports or contradicts the proposition.",
            "qualification_review": "Compare original source wording with claims, especially proposed versus confirmed events.", "publishers_with_related_text": len(publishers),
            "distinct_domains_reviewed": len(set(source_domains)),
            "extra_pages_on_existing_domains": len(source_domains) - len(set(source_domains)),
            "identical_passages_repeated": duplicate_passages,
            "similar_passages_flagged": near_duplicate_passages,
            "publisher_count_is_not_independent_confirmation": True,
            "final_result": "INSUFFICIENT EVIDENCE — NOT VERIFIED",
            "explanation": "Matching vocabulary and different domains do not prove a claim. Identical or highly similar passages may be copied or syndicated. Text similarity is a review flag, not proof of shared authorship or independent sourcing."}
