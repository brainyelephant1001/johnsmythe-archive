from claim_report import create_report

def test_report_limit():
    report = create_report(" ".join(["claim"] * 2000), ["https://example.org/" + "x" * 1000] * 12)
    assert len(report.split()) <= 500

def test_no_unsourced_verdict():
    report = create_report("An allegation", [])
    assert "UNVERIFIED" in report
    assert "No records have been reviewed" in report
    assert "Not assessed" in report

def test_search_lead_is_not_claim_verification():
    report = create_report("A disputed public claim", ["https://www.parliament.uk/"])
    assert "possible leads" in report
    assert "no record has been checked" in report
    assert "UNVERIFIED" in report
