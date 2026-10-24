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


def test_inspected_passages_remain_unverified_and_attributed():
    report = create_report("Oxford Mail Bicester disputed caption", inspected=[{"url": "https://www.oxfordmail.co.uk/article", "passages": ["This is a retrieved passage mentioning Bicester."]}])
    assert "RETRIEVED PASSAGE — REQUIRES ORIGINAL-SOURCE CHECK" in report
    assert "https://www.oxfordmail.co.uk/article" in report
    assert "Extracted text (not validated)" in report
    assert report.strip().endswith("INSUFFICIENT EVIDENCE — NOT VERIFIED")
    assert len(report.split()) <= 500


def test_report_flags_missing_qualifications_without_declaring_falsehood():
    report = create_report("Government confirms 50000 homes", inspected=[{"url":"https://www.gov.uk/homes","passages":["Government proposed up to 50000 homes subject to approval."]}])
    assert "SOURCE QUALIFICATIONS FOR REVIEW" in report
    assert "Check whether the claim omits" in report
    assert "not findings of falsehood" in report
    assert report.strip().endswith("INSUFFICIENT EVIDENCE — NOT VERIFIED")


def test_report_distinguishes_allegation_from_court_finding():
    report = create_report('An allegation in a court proceeding')
    assert 'EVIDENCE CLASSIFICATION' in report
    assert 'procedural request, not guilt' in report
    assert 'not authenticated automatically' in report
    assert report.strip().endswith('INSUFFICIENT EVIDENCE — NOT VERIFIED')


def test_unrelated_reports_do_not_include_criminal_court_warning():
    report = create_report('Council proposes a new housing scheme')
    assert 'EVIDENCE CLASSIFICATION' in report
    assert 'court attendance notice' not in report.lower()
    assert 'verified records' in report


def test_retrieved_passages_not_misdescribed_as_unread_records():
    report = create_report('A claim about a published policy', sources=['https://www.gov.uk/test'], inspected=[{'url':'https://www.gov.uk/test','passages':['A relevant source passage was retrieved.']}])
    assert 'Retrieved passages are listed below for review' in report
    assert 'no record has been checked' not in report
    assert report.strip().endswith('INSUFFICIENT EVIDENCE — NOT VERIFIED')


def test_reader_friendly_explanation_does_not_claim_corroboration():
    report = create_report(
        "Riyadh airport reports twelve deaths after a strike",
        inspected=[{"url": "https://www.bbc.com/news/example",
                    "passages": ["Officials reported an airport attack that killed twelve people."]}]
    )
    assert "WHAT THIS MEANS" in report
    assert "WHAT STILL NEEDS CHECKING" in report
    assert "does not independently establish" in report
    assert report.strip().endswith("INSUFFICIENT EVIDENCE — NOT VERIFIED")
    assert len(report.split()) <= 500


def test_quick_summary_is_plain_english_and_flags_changed_figures():
    from claim_report import create_plain_summary
    inspected = [
        {"url": "https://www.bbc.com/news/a", "passages": ["The Riyadh airport attack killed 12 people."]},
        {"url": "https://www.theguardian.com/world/a", "passages": ["A later report said the Riyadh airport strike killed 13 people."]},
    ]
    result = create_plain_summary("12 people died in Riyadh", inspected=inspected)
    assert "WHAT JOHN FOUND" in result
    assert "bbc.com" in result and "theguardian.com" in result
    assert "12 and 13 deaths" in result
    assert "Figures may have changed" in result
    assert result.count("NOT VERIFIED") == 1
    assert len(result.split()) <= 110


def test_quick_summary_explains_when_no_sources_read():
    from claim_report import create_plain_summary
    result = create_plain_summary("A claim", sources=["https://www.bbc.com/news/a"])
    assert "could not read relevant article text" in result
    assert "NOT VERIFIED" in result


def test_quick_summary_attributes_reporting_and_understands_passive_death_counts():
    from claim_report import create_plain_summary
    sources = [
        {"url": "https://www.independent.co.uk/story", "passages": ["At least 12 people were killed after the airport attack."]},
        {"url": "https://www.theguardian.com/story", "passages": ["A subsequent report said 13 people were killed at the airport."]},
    ]
    result = create_plain_summary("12 killed at airport", inspected=sources)
    assert "independent.co.uk reports:" in result
    assert "theguardian.com reports:" in result
    assert "12 and 13 deaths" in result
    assert "❔ NOT VERIFIED" in result
    assert len(result.split()) <= 140


def test_multi_day_total_not_compared_with_single_airport_attack():
    from claim_report import create_plain_summary
    sources = [
        {"url": "https://www.independent.co.uk/example", "passages": [
            "At least 12 people were killed in a strike on the Riyadh airport on Saturday.",
            "At least 18 people were killed in airport attacks over recent days."
        ]},
        {"url": "https://www.theguardian.com/example", "passages": [
            "The attack on Saturday killed 13 people at the airport."
        ]},
    ]
    result = create_plain_summary("12 people killed Saturday at Riyadh airport", inspected=sources)
    assert "12 and 13 deaths" in result
    assert "18 deaths" not in result
    assert "12 and 13 and 18" not in result
    assert "❔ NOT VERIFIED" in result
