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


def test_each_claim_statement_gets_own_cautious_source_leads():
    result = assess_passages(
        "An airport strike killed 12 people on Saturday. Airlines were warned to avoid Saudi airports.",
        [{"url":"https://www.bbc.com/news/test","passages":[
            "Reports said an airport strike killed 12 people on Saturday.",
            "Airlines were warned to avoid Saudi airports and airspace."
        ]}]
    )
    checks = result["claim_checks"]
    assert len(checks) == 2
    assert all(check["status"] == "❔ NOT ESTABLISHED" for check in checks)
    assert all(check["related_sources"] for check in checks)
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"


def test_unrelated_passages_cannot_turn_into_positive_claim_verdicts():
    result = assess_passages("A council approved 100 houses in Bicester.", [
        {"url":"https://www.gov.uk/test", "passages":["Researchers examined wildlife around an airport."]}
    ])
    assert result["claim_checks"][0]["status"] == "❔ NOT ESTABLISHED"
    assert not result["claim_checks"][0]["related_sources"]


def test_statement_leads_prioritise_matching_number_and_distinct_sources():
    claim = "The airport attack killed 12 people on Saturday."
    records = [
        {"url": "https://www.bbc.com/news/a", "passages": [
            "The airport attack killed 13 people on Saturday.",
            "The airport attack killed 12 people on Saturday."
        ]},
        {"url": "https://www.independent.co.uk/news/a", "passages": [
            "The airport attack killed 12 people on Saturday."
        ]},
    ]
    check = assess_passages(claim, records)["claim_checks"][0]
    assert len(check["related_sources"]) == 2
    assert check["related_sources"][0]["same_numbers"] == ["12"]
    assert check["related_sources"][0]["excerpt"].endswith("12 people on Saturday.")
    assert check["related_sources"][0]["url"] != check["related_sources"][1]["url"]
    assert check["status"] == "❔ NOT ESTABLISHED"


def test_same_day_event_outweighs_later_unrelated_attack():
    claim = "The airport attack killed 12 people on Saturday."
    records = [
        {"url":"https://www.bbc.com/news/example", "passages":[
            "The airport attack killed 12 people on Sunday, after further fighting.",
            "The airport attack killed 12 people on Saturday, officials reported."
        ]},
        {"url":"https://www.theguardian.com/example", "passages":[
            "The airport attack killed 18 people in airport attacks over recent days."
        ]},
    ]
    leads = assess_passages(claim, records)["claim_checks"][0]["related_sources"]
    assert leads[0]["excerpt"].find("Saturday") != -1
    other = [x for x in leads if "over recent days" in x["excerpt"]]
    assert other and other[0]["context_warnings"]
    assert leads[0]["context_warnings"] == []
    assert all(x.get("context_warnings") is not None for x in leads)


def test_statement_relation_is_descriptive_not_a_truth_verdict():
    missing = assess_passages("Council approved 100 new houses in Bicester.", [])
    assert missing["claim_checks"][0]["source_relation"] == "NO RELATED PASSAGE FOUND"
    assert "not evidence the claim is false" in missing["claim_checks"][0]["note"]

    related = assess_passages("Airport attack killed 12 people on Saturday.", [
        {"url":"https://www.bbc.com/news/test", "passages":[
            "The airport attack killed 12 people on Saturday, authorities reported."
        ]}
    ])
    assert related["claim_checks"][0]["source_relation"] == "RELATED REPORTING FOUND"
    assert related["claim_checks"][0]["status"] == "❔ NOT ESTABLISHED"

    other_day = assess_passages("Airport attack killed 12 people on Saturday.", [
        {"url":"https://www.bbc.com/news/test", "passages":[
            "The airport attack killed 12 people on Sunday, authorities reported."
        ]}
    ])
    assert other_day["claim_checks"][0]["source_relation"] == "POSSIBLE CONTEXT MISMATCH"
    assert other_day["claim_checks"][0]["status"] == "❔ NOT ESTABLISHED"


def test_statement_number_unmatched_is_not_marked_false():
    outcome = assess_passages("Airport attack killed 12 people Saturday.", [
        {"url":"https://www.bbc.com/news/test", "passages":[
            "The airport attack killed 13 people Saturday."
        ]}
    ])
    assert outcome["claim_checks"][0]["source_relation"] == "FIGURES NOT MATCHED"
    assert outcome["claim_checks"][0]["status"] == "❔ NOT ESTABLISHED"


def test_nationality_casualty_breakdown_requires_relevant_nationality_details():
    statement = ("Four Saudis, two people from Bangladesh and one person each from "
                 "the US, Jordan, Palestine, Syria, Sudan and Egypt were killed, "
                 "according to the Saudi civil aviation authority.")
    records = [
        {"url":"https://www.bbc.com/news/test", "passages":[
            "8 October: King Khalid airport in Riyadh was subject to two attacks that killed three Saudi Arabian nationals, according to Saudi civil aviation authority."
        ]},
        {"url":"https://www.theguardian.com/world/test", "passages":[
            "An unidentified projectile hit the Saudi airport killing one person, according to Saudi civil aviation authorities."
        ]},
    ]
    check = assess_passages(statement, records)["claim_checks"][0]
    assert check["related_sources"] == []
    assert check["source_relation"] == "NO RELATED PASSAGE FOUND"
    assert check["status"] == "❔ NOT ESTABLISHED"


def test_multiple_named_attack_days_require_both_to_support_specific_comparison():
    statement = ("The Houthi statement on Sunday did not refer to Saturday's attack, "
                 "but they said they were behind strikes on Thursday.")
    sources = [{"url": "https://www.bbc.com/news/test", "passages": [
        "The Houthis claimed multiple strikes in the past 24 hours including Saturday's airport attack.",
        "On Sunday the Houthis discussed Saturday's attack and Thursday's earlier strikes."
    ]}]
    checks = assess_passages(statement, sources)["claim_checks"][0]
    assert len(checks["related_sources"]) == 1
    assert "Thursday" in checks["related_sources"][0]["excerpt"]
    assert checks["status"] == "❔ NOT ESTABLISHED"


def test_bbc_airport_four_statement_acceptance_regression():
    """Real beta feedback: casualty nationality details must not be inferred from a different attack."""
    claim = (
        "Yemen's Houthis warned aviation firms against Saudi airports after 12 people were killed at Riyadh airport. "
        "More than 300 were injured in Saturday's airport attack. "
        "The statement on Sunday did not directly refer to Saturday's attack, but the group said it attacked on Thursday. "
        "Four Saudis, two people from Bangladesh and one each from Jordan, Palestine, Syria, Sudan and Egypt were killed according to Saudi aviation authority."
    )
    records = [
        {"url": "https://www.bbc.com/news/live/test", "passages": [
            "It comes after Yemen's Houthis warned aviation firms and passengers against using Saudi airports and airspace.",
            "The Houthi group claimed multiple attacks including the airport attack on Saturday.",
            "8 October: the airport was subject to attacks that killed three Saudi Arabian nationals, according to aviation officials."
        ]},
        {"url": "https://www.independent.co.uk/news/test", "passages": [
            "Houthi forces warned airlines not to use the Riyadh airport after 12 people were killed and more than 300 injured on Saturday."
        ]},
        {"url": "https://www.theguardian.com/world/test", "passages": [
            "The Saturday airport attack killed 13 people and injured more than 300.",
            "A projectile hit an airport terminal, killing one person according to Saudi aviation authorities."
        ]}
    ]
    result = assess_passages(claim, records)
    checks = result["claim_checks"]
    assert len(checks) == 4
    assert checks[0]["related_sources"]
    assert checks[1]["related_sources"]
    assert checks[2]["source_relation"] == "NO RELATED PASSAGE FOUND"
    assert checks[3]["source_relation"] == "NO RELATED PASSAGE FOUND"
    assert checks[3]["related_sources"] == []
    assert all(check["status"] == "❔ NOT ESTABLISHED" for check in checks)
    assert result["final_result"] == "INSUFFICIENT EVIDENCE — NOT VERIFIED"
