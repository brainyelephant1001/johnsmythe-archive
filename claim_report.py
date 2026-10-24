"""Generate reader-friendly summaries and a detailed, unverified worksheet."""
import re
from urllib.parse import urlsplit
from evidence_matrix import assess_passages

def _reported_fatalities(text):
    """Catch common phrasing only. These are *reported* counts, not verified totals."""
    patterns = [
        r"\bkilled\s+(\d{1,3})\s+(?:people|passengers|civilians)\b",
        r"\b(\d{1,3})\s+(?:people|passengers|civilians)\s+(?:were\s+|have\s+been\s+)?killed\b",
        r"\b(\d{1,3})\s+deaths\b",
        r"\b(?:death toll|toll|number of deaths)\s+(?:rose\s+)?(?:to|of|at)\s+(\d{1,3})\b",
    ]
    return {int(number) for pattern in patterns for number in re.findall(pattern, text.lower())}


def create_plain_summary(claim, sources=None, inspected=None):
    """Brief attributable findings; extracted reporting is not independent proof."""
    sources = list(sources or [])[:8]
    inspected = [r for r in (inspected or [])[:3]
                 if isinstance(r, dict) and isinstance(r.get("passages"), list)
                 and any(isinstance(p, str) and p.strip() for p in r["passages"])]
    lines = ["JOHN SMYTHE — QUICK RESULT", "❔ NOT VERIFIED — evidence needs checking"]
    if inspected:
        publishers = []
        source_samples = []
        counts = set()
        for record in inspected:
            host = (urlsplit(str(record.get("url", ""))).hostname or "unknown source").removeprefix("www.")
            if host not in publishers:
                publishers.append(host)
            passages = [p.strip() for p in record["passages"] if isinstance(p, str) and p.strip()]
            for passage in passages:
                # A multi-day or multi-attack total must not be compared with
                # the Saturday airport attack's death toll.
                broad_scope = re.search(
                    r"\b(?:over (?:recent|several|the past) days|in (?:multiple|several|airport) attacks"
                    r"|across (?:several|multiple) attacks|in recent attacks"
                    r"|over the (?:past|last) \d+ days)\b",
                    passage.lower(),
                )
                if not broad_scope:
                    counts.update(_reported_fatalities(passage))
            if passages and len(source_samples) < 2:
                sample = re.sub(r"\s+", " ", passages[0])
                if len(sample) > 165:
                    sample = sample[:162].rsplit(" ", 1)[0] + "…"
                source_samples.append(host + " reports: " + sample)
        lines.append("WHAT JOHN FOUND\nRelated reporting was read from " + ", ".join(publishers) + ".")
        if source_samples:
            lines.append("WHAT SOURCES SAY\n" + "\n".join(source_samples))
        if len(counts) > 1:
            lines.append("⚠️ FIGURES TO CHECK\nSource extracts mention " +
                         " and ".join(str(n) for n in sorted(counts)[:3]) +
                         " deaths. Figures may have changed as reports were updated.")
        lines.append("WHAT THIS MEANS\nThese are news reports, not independent confirmation of every detail.")
        lines.append("NEXT STEP\nCheck original statements, dates and later corrections.")
    elif sources:
        lines.extend(["WHAT JOHN FOUND\nJohn found links but could not read relevant article text.",
                      "NEXT STEP\nOpen original sources and check the evidence."])
    else:
        lines.extend(["WHAT JOHN FOUND\nNo source pages have been checked.",
                      "NEXT STEP\nFind original reporting and supporting records."])
    lines.append("Full source extracts are available in the detailed evidence section.")
    return "\n\n".join(lines)

def create_report(claim, sources=None, evidence=None, inspected=None, original_url=""):
    sources = list(sources or [])[:5]
    evidence = list(evidence or [])[:5]
    inspected = list(inspected or [])[:3]
    claim = " ".join(str(claim or "").split()[:85])
    parts = [
        "JOHN SMYTHE RESEARCH - PRELIMINARY WORKSHEET",
        "STATUS: UNVERIFIED — NOT FOR RELIANCE AS A FACT-CHECK",
        "CLAIM",
        claim or "No claim supplied.",
        "WHAT WE FOUND",
        ("Retrieved passages are listed below for review; factual support has not been established." if inspected else "The search returned possible leads, but no record has been checked against this claim." if sources else "No records have been reviewed against this claim."),
        "WHAT THIS MEANS",
        ("The app found publisher text related to the submitted claim. Reporting the same event does not independently establish the underlying facts. Check original statements, dates and subsequent corrections." if inspected else "No article passages have yet been examined. Search links alone cannot substantiate the claim."),
        "WHAT STILL NEEDS CHECKING",
        ("Original official statements, publication dates, whether reports rely on the same source, and any later updates or contradictions." if inspected else "Open original documents or articles and obtain directly attributable source passages."),
        "EVIDENCE EXCERPTS FOR HUMAN REVIEW",
        "User-provided excerpts require checking against the original source.",
        "EVIDENCE CLASSIFICATION",
        "A source reporting an allegation is not proof the allegation is true. Separate source statements, verified records, and opinions. Images supplied by users have not been authenticated." if not any(word in claim.lower() for word in ("court", "convict", "police", "assault", "arrest", "charge", "criminal", "guilt", "trial")) else "An allegation requires proof. A court attendance notice is a procedural request, not guilt. Court findings must be checked against official records. User-supplied images are not authenticated automatically.",
        "EVIDENCE ASSESSMENT",
        "Related passages have been supplied for review, but they have not been independently authenticated or evaluated for factual support." if inspected else "Not assessed. Search results do not establish truth or falsity.",
        "IMPORTANT LIMITATION",
        ("Publisher pages were retrieved, but their statements have not been corroborated against primary records. Do not quote this worksheet as proof or as a verified finding." if inspected else "No independent source-content verification has been performed. Do not quote this worksheet as proof or as a verified finding."),
        "CONCLUSION",
        "Check primary evidence before reaching a conclusion.",
        "ORIGINAL LINK SUPPLIED BY USER",
        ((str(original_url)[:300] + " — Submitted link only; this address has not been inspected or authenticated by this report.") if original_url else "Not supplied."),
        "SOURCES - RESEARCH LEADS ONLY",
    ]
    # A source URL is a research lead, not evidence of a claim's accuracy.
    for excerpt in evidence:
        if isinstance(excerpt, str) and excerpt.strip():
            parts.append('Submitted excerpt (unverified): ' + ' '.join(excerpt.split()[:45]))
    for record in inspected:
        if isinstance(record, dict):
            url = str(record.get("url", ""))[:250]
            passages = record.get("passages", [])
            parts.append("RETRIEVED PASSAGE — REQUIRES ORIGINAL-SOURCE CHECK: " + url)
            if isinstance(passages, list):
                for passage in passages[:2]:
                    if isinstance(passage, str):
                        parts.append("Extracted text (not validated): " + " ".join(passage.split()[:35]))
    if inspected:
        assessment = assess_passages(claim, inspected)
        parts.append("SOURCE QUALIFICATIONS FOR REVIEW")
        for source_assessment in assessment["sources"]:
            qualifiers = source_assessment.get("possible_omitted_qualifications", [])
            if qualifiers:
                parts.append(source_assessment["url"][:180] + ": Check whether the claim omits " + ", ".join(qualifiers) + " wording.")
        parts.append("These are language-based review prompts, not findings of falsehood or intent.")
    parts.extend(str(source)[:250] for source in sources)
    if not sources:
        parts.append("None.")
    parts.extend(["FINAL INVESTIGATION RESULT", "INSUFFICIENT EVIDENCE — NOT VERIFIED"])
    # Preserve readable section breaks instead of flattening the report.
    report = "\n\n".join(parts)
    if len(report.split()) > 500:
        # Always preserve the final result even when submitted text is long.
        closing = "\n\nFINAL INVESTIGATION RESULT\n\nINSUFFICIENT EVIDENCE — NOT VERIFIED"
        prefix = " ".join(report.split()[:470])
        report = prefix + closing
    return report
