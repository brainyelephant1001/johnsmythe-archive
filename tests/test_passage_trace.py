"""Passage trace regression tests for the V3 investigation engine."""
from evidence_matrix import assess_passages


def test_passage_trace_links_excerpt_to_source():
    result = assess_passages("Council announced a proposed housing reform", [
        {"url": "https://example.org/record", "passages": [
            "The council proposed housing reform, subject to approval.",
            "Unrelated material."
        ]}
    ])
    source = result["sources"][0]
    assert source["url"] == "https://example.org/record"
    assert source["passage_trail"][0]["passage_number"] == 1
    assert "subject to approval" in source["passage_trail"][0]["excerpt"]
    assert "uncertainty" in source["passage_trail"][0]["qualification_flags"]
    assert "NOT PROOF" in source["passage_trail"][0]["assessment"]
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"


def test_passage_trace_never_invents_verification():
    result = assess_passages("Government confirmed grant funding", [
        {"url": "https://example.net/a", "passages": ["Government confirmed grant funding."]}
    ])
    assert "AUTHENTICITY NOT VERIFIED" in result["sources"][0]["passage_trail"][0]["provenance"]
    assert "does not fetch or authenticate" in result["passage_trail_limitations"]
