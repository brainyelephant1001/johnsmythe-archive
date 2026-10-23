"""Generate an explicitly unverified, short research worksheet."""

def create_report(claim, sources=None, evidence=None):
    sources = list(sources or [])[:5]
    evidence = list(evidence or [])[:5]
    claim = " ".join(str(claim or "").split()[:120])
    parts = [
        "JOHN SMYTHE RESEARCH - PRELIMINARY WORKSHEET",
        "PRELIMINARY INVESTIGATION — NOT FOR RELIANCE AS A FACT-CHECK",
        "CLAIM",
        claim or "No claim supplied.",
        "WHAT WE FOUND",
        "The search returned possible leads, but no record has been checked against this claim." if sources else "No records have been reviewed against this claim.",
        "EVIDENCE EXCERPTS FOR HUMAN REVIEW",
        "User-provided excerpts require checking against the original source.",
        "EVIDENCE ASSESSMENT",
        "Not assessed. Search results do not establish truth or falsity.",
        "IMPORTANT LIMITATION",
        "No independent source-content verification has been performed. Do not quote this worksheet as proof or as a verified finding.",
        "CONCLUSION",
        "Check primary evidence before reaching a conclusion.",
        "SOURCES - RESEARCH LEADS ONLY",
    ]
    # A source URL is a research lead, not evidence of a claim's accuracy.
    for excerpt in evidence:
        if isinstance(excerpt, str) and excerpt.strip():
            parts.append('Submitted excerpt (unverified): ' + ' '.join(excerpt.split()[:45]))
    parts.extend(str(source)[:250] for source in sources)
    if not sources:
        parts.append("None.")
    parts.extend(["FINAL INVESTIGATION RESULT", "INSUFFICIENT EVIDENCE — NOT VERIFIED"])
    # Preserve readable section breaks instead of flattening the report.
    report = "\n\n".join(parts)
    if len(report.split()) > 500:
        # Always preserve the final result even when submitted text is long.
        closing = "\\n\\nFINAL INVESTIGATION RESULT\\n\\nINSUFFICIENT EVIDENCE — NOT VERIFIED"
        prefix = " ".join(report.split()[:470])
        report = prefix + closing
    return report
