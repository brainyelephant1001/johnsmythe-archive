"""Generate reader-friendly summaries and a detailed, unverified worksheet."""
import re
from urllib.parse import urlsplit
from evidence_matrix import assess_passages

def create_plain_summary(claim, sources=None, inspected=None):
    """Short, source-attributed overview; never infer that keyword matches prove a claim."""
    sources = list(sources or [])[:8]
    inspected = [r for r in (inspected or [])[:3] if isinstance(r, dict) and r.get("passages")]
    difference = ""
    if inspected:
        publishers = []
        for record in inspected:
            host = (urlsplit(str(record.get("url", ""))).hostname or "unknown source").removeprefix("www.")
            if host not in publishers:
                publishers.append(host)
        found = "John read relevant text from " + ", ".join(publishers) + "."
        status = "The articles discuss the claim, but that does not by itself prove every detail."
        actions = "Check original statements and any later updates."
        # Surface only explicit differences in reported fatality counts;
        # never assume that differing counts are simultaneous or contradictory.
        texts = " ".join(str(p) for r in inspected for p in r.get("passages", []) if isinstance(p, str))
        counts = sorted({int(a or b) for a, b in re.findall(r"\b(?:killed\s+(\d+)\s+people|(\d+)\s+(?:people\s+)?(?:killed|deaths))\b", texts.lower())})
        if len(counts) > 1:
            difference = "⚠️ FIGURES TO CHECK\\nSources mention " + " and ".join(str(n) for n in counts[:3]) + " deaths. These may reflect later updates, not a contradiction."
    elif sources:
        found = "John found search links, but could not read relevant article text."
        status = "The claim has not been checked against source content."
        actions = "Open the original links and seek direct evidence."
    else:
        found = "No source articles have been checked yet."
        status = "The claim remains unchecked."
        actions = "Search for original reporting and supporting records."
    return "\n\n".join([
        "JOHN SMYTHE — QUICK RESULT",
        "❔ NOT VERIFIED — evidence needs checking",
        "WHAT JOHN FOUND\n" + found,
        "WHAT IT MEANS\n" + status,
        *( [difference] if difference else [] ),
        "WHAT TO CHECK NEXT\n" + actions,
        "This is a research summary, not a fact-check verdict. Full sources and extracts are available below."
    ])

def create_report(claim, sources=None, evidence=None, inspected=None):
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
