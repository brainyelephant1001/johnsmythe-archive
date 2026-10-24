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
