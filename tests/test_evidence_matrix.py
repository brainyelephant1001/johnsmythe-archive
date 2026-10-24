from evidence_matrix import assess_passages

def test_matching_words_cannot_verify_a_claim():
    result = assess_passages("Oxford Mail called Bicester march far-right", [
        {"url":"https://www.oxfordmail.co.uk/a","passages":["Oxford Mail and the Bicester march were discussed."]},
        {"url":"https://www.oxfordmail.co.uk/b","passages":["Bicester march was reported by Oxford Mail."]},
    ])
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"
    assert result["publishers_with_related_text"] == 1

def test_empty_passages_are_not_evidence():
    result = assess_passages("A public claim", [{"url":"https://www.gov.uk/a","passages":[]}])
    assert result["sources"][0]["status"] == "NO MATCHING PASSAGES"


def test_identical_passages_across_domains_not_independent_proof():
    repeated = "The Bicester march was described in a public report as controversial."
    result = assess_passages("Bicester march described as controversial", [
        {"url": "https://www.oxfordmail.co.uk/a", "passages": [repeated]},
        {"url": "https://www.bbc.co.uk/b", "passages": [repeated]},
    ])
    assert result["identical_passages_repeated"] == 1
    assert result["sources"][1]["duplicate_passages"] == 1
    assert result["publisher_count_is_not_independent_confirmation"] is True
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"


def test_similar_but_not_identical_passages_are_review_flags():
    first = "The local council stated that the community march would take place on Saturday morning near the station."
    second = "The local council stated that the community march would take place on Saturday morning by the station."
    result = assess_passages("Community march on Saturday morning", [
        {"url": "https://www.bbc.co.uk/a", "passages": [first]},
        {"url": "https://www.theguardian.com/b", "passages": [second]},
    ])
    assert result["similar_passages_flagged"] == 1
    assert result["sources"][1]["possible_reworded_duplicates"] == 1
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"


def test_domains_are_counted_separately_from_pages():
    result = assess_passages("Bicester march reporting", [
        {"url":"https://www.oxfordmail.co.uk/one","passages":[]},
        {"url":"https://oxfordmail.co.uk/two","passages":[]},
        {"url":"https://www.bbc.co.uk/three","passages":[]},
    ])
    assert result["distinct_domains_reviewed"] == 2
    assert result["extra_pages_on_existing_domains"] == 1
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"


def test_qualifier_omission_is_review_flag_not_verdict():
    result = assess_passages("Government confirms 50000 homes", [{"url":"https://www.gov.uk/example", "passages":["The government proposed up to 50000 homes subject to approval."]}])
    assert "proposal" in result["sources"][0]["possible_omitted_qualifications"]
    assert "uncertainty" in result["sources"][0]["possible_omitted_qualifications"]
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"
