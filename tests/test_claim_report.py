from claim_report import create_report

def test_report_limit():
    report = create_report(" ".join(["claim"] * 2000), ["https://example.org/" + "x" * 1000] * 12)
    assert len(report.split()) <= 500

def test_no_unsourced_verdict():
    report = create_report("An allegation", [])
    assert "UNVERIFIED" in report
    assert "No reviewed sources" in report
    assert "Not assessed" in report
