from claim_report import create_report

def test_report_limit():
    report = create_report(" ".join(["claim"] * 2000), ["https://example.org/" + "x" * 1000] * 12)
    assert len(report.split()) <= 500

def test_no_unsourced_verdict():
    report = create_report("An allegation", [])
    assert "NOT VERIFIED" in report
    assert "No records have been reviewed" in report
    assert "Not assessed" in report

def test_search_lead_is_not_claim_verification():
    report = create_report("A disputed public claim", ["https://www.parliament.uk/"])
    assert "possible leads" in report
    assert "no record has been checked" in report
    assert "INSUFFICIENT EVIDENCE — NOT VERIFIED" in report

def test_excerpt_not_presented_as_verified():
    report = create_report("A claim", evidence=["An article states something disputed."])
    assert "Submitted excerpt (unverified)" in report
    assert "require checking" in report
    assert "UNVERIFIED" in report

def test_no_verified_label_even_with_multiple_links():
    report = create_report("A contested allegation", ["https://www.parliament.uk/"] * 5, ["A quoted passage"])
    assert "FINAL INVESTIGATION RESULT" in report
    assert report.strip().endswith("INSUFFICIENT EVIDENCE — NOT VERIFIED")
    assert "NOT FOR RELIANCE AS A FACT-CHECK" in report
    assert "Do not quote this worksheet as proof" in report
    assert len(report.split()) <= 500
