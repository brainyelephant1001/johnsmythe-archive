"""Generate an explicitly unverified, short research worksheet."""

def create_report(claim, sources=None):
    sources = list(sources or [])[:5]
    claim = " ".join(str(claim or "").split()[:120])
    parts = [
        "JOHN SMYTHE RESEARCH - PRELIMINARY WORKSHEET",
        "STATUS: UNVERIFIED",
        "CLAIM",
        claim or "No claim supplied.",
        "WHAT WE FOUND",
        "Potential sources are listed below for review." if sources else "No reviewed sources supplied.",
        "EVIDENCE ASSESSMENT",
        "Not assessed. Search results do not establish truth or falsity.",
        "CONCLUSION",
        "Check primary evidence before reaching a conclusion.",
        "SOURCES - RESEARCH LEADS ONLY",
    ]
    parts.extend(str(source)[:250] for source in sources)
    if not sources:
        parts.append("None.")
    # Preserve readable section breaks instead of flattening the report.
    report = "\\n\\n".join(parts)
    if len(report.split()) > 500:
        report = " ".join(report.split()[:500])
    return report
