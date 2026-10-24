"""Basic intake smoke tests; use pytest to run."""
from io import BytesIO
from server import server

def test_page_available():
    client = server.test_client()
    response = client.get("/investigate")
    assert response.status_code == 200
    assert b"Claims Investigation" in response.data

def test_text_extraction():
    client = server.test_client()
    response = client.post("/api/claim-extract", data={"file": (BytesIO(b"Test claim with a source"), "note.txt")}, content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.get_json()["text"] == "Test claim with a source"

def test_unsupported_upload():
    client = server.test_client()
    response = client.post("/api/claim-extract", data={"file": (BytesIO(b"abc"), "bad.exe")}, content_type="multipart/form-data")
    assert response.status_code == 415

def test_oversize_upload():
    client = server.test_client()
    response = client.post("/api/claim-extract", data={"file": (BytesIO(b"a" * (5 * 1024 * 1024 + 1)), "huge.txt")}, content_type="multipart/form-data")
    assert response.status_code == 413

def test_pdf_extraction():
    from reportlab.pdfgen import canvas
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.drawString(50, 750, "Parliamentary claim test")
    pdf.save()
    stream.seek(0)
    response = server.test_client().post("/api/claim-extract", data={"file": (stream, "claim.pdf")}, content_type="multipart/form-data")
    assert response.status_code == 200
    assert "Parliamentary claim test" in response.get_json()["text"]

def test_docx_extraction():
    from docx import Document
    document = Document()
    document.add_paragraph("Government source investigation")
    stream = BytesIO()
    document.save(stream)
    stream.seek(0)
    response = server.test_client().post("/api/claim-extract", data={"file": (stream, "claim.docx")}, content_type="multipart/form-data")
    assert response.status_code == 200
    assert "Government source investigation" in response.get_json()["text"]

def test_invalid_pdf():
    response = server.test_client().post("/api/claim-extract", data={"file": (BytesIO(b"not a pdf"), "claim.pdf")}, content_type="multipart/form-data")
    assert response.status_code == 400

def test_empty_scan_warning():
    from reportlab.pdfgen import canvas
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.showPage()
    pdf.save()
    stream.seek(0)
    response = server.test_client().post("/api/claim-extract", data={"file": (stream, "empty.pdf")}, content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.get_json()["warning"]

def test_private_extracted_text_not_cached():
    response = server.test_client().post("/api/claim-extract", data={"file": (BytesIO(b"Temporary content"), "note.txt")}, content_type="multipart/form-data")
    assert response.headers["Cache-Control"] == "no-store"

def test_preliminary_report_endpoint():
    response = server.test_client().post("/api/claim-preview", json={"claim": "An allegation about public records", "sources": []})
    assert response.status_code == 200
    assert "UNVERIFIED" in response.get_json()["report"]
    assert response.headers["Cache-Control"] == "no-store"

def test_preliminary_report_rejects_invalid_inputs():
    client = server.test_client()
    assert client.post("/api/claim-preview", json={"claim": "", "sources": []}).status_code == 400
    assert client.post("/api/claim-preview", json={"claim": "Allegation", "sources": ["a"] * 6}).status_code == 400

def test_submit_claim_after_document_extraction():
    client = server.test_client()
    extracted = client.post("/api/claim-extract", data={"file": (BytesIO(b"Claim about a parliamentary decision"), "sample.txt")}, content_type="multipart/form-data")
    assert extracted.status_code == 200
    text = extracted.get_json()["text"]
    preview = client.post("/api/claim-preview", json={"claim": text, "sources": ["https://www.parliament.uk/"]})
    assert preview.status_code == 200
    result = preview.get_json()["report"]
    assert "Claim about a parliamentary decision" in result
    assert "https://www.parliament.uk/" in result
    assert "UNVERIFIED" in result
    assert len(result.split()) <= 500

def test_document_endpoint_isolation():
    client = server.test_client()
    first = client.post("/api/claim-extract", data={"file": (BytesIO(b"PRIVATE-DOC-ALPHA"), "one.txt")}, content_type="multipart/form-data")
    second = client.post("/api/claim-extract", data={"file": (BytesIO(b"PUBLIC-DOC-BETA"), "two.txt")}, content_type="multipart/form-data")
    assert first.status_code == second.status_code == 200
    assert "PRIVATE-DOC-ALPHA" not in second.get_json()["text"]

def test_excerpt_preview():
    client = server.test_client()
    response = client.post('/api/claim-preview', json={'claim':'Sample claim','evidence':['Quoted passage']})
    assert response.status_code == 200
    assert 'Submitted excerpt (unverified)' in response.get_json()['report']

def test_long_excerpt_rejected():
    response = server.test_client().post('/api/claim-preview', json={'claim':'Sample claim','evidence':['x' * 2001]})
    assert response.status_code == 400


def test_article_endpoint_routes_official_and_news_pages():
    from unittest.mock import patch
    with patch("claim_intake.inspect_source", return_value={"assessment":"CANDIDATE PASSAGES ONLY"}) as official, patch("claim_intake.inspect_article", return_value={"assessment":"PUBLISHER TEXT EXTRACT"}) as news:
        client = server.test_client()
        one = client.post("/api/article-inspect", json={"url":"https://www.gov.uk/example","query":"Bicester march reporting"})
        two = client.post("/api/article-inspect", json={"url":"https://www.oxfordmail.co.uk/story","query":"Bicester march reporting"})
        assert one.status_code == two.status_code == 200
        official.assert_called_once()
        news.assert_called_once()

def test_article_endpoint_rejects_bad_inputs():
    client = server.test_client()
    assert client.post("/api/article-inspect", json={"url":"http://example.org","query":"Bicester march reporting"}).status_code == 400
    assert client.post("/api/article-inspect", json={"url":"https://www.gov.uk","query":"x"}).status_code == 400


def test_draft_save_resume_controls_present():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert 'id="saveDraft"' in page
    assert 'id="resumeDraft"' in page
    assert "localStorage.setItem(DRAFT_KEY" in page
    assert "localStorage.removeItem(DRAFT_KEY" in page
    assert "Uploaded files are not saved" in page


def test_one_click_investigation_workflow_visible():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert 'id="investigateAll"' in page
    assert "Investigate automatically" in page
    assert "Searching the web..." in page
    assert "/api/evidence-matrix" in page


def test_source_reader_prioritises_supported_hostnames():
    page = server.test_client().get('/investigate').get_data(as_text=True)
    assert 'function readableSource(url)' in page
    assert 'researchSources.filter(readableSource).slice(0,3)' in page
    assert 'www.oxfordmail.co.uk' in page


def test_qualification_flags_displayed_in_comparison_view():
    page = server.test_client().get('/investigate').get_data(as_text=True)
    assert 'Check omitted qualifiers:' in page
    assert 'possible_omitted_qualifications' in page


def test_auto_investigation_distinguishes_empty_search_from_completed_review():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "No independent sources found. This is an unverified claim preview" in page
    assert "The claim remains UNVERIFIED" in page
    assert "PASSAGE TRACE (TEXT NOT AUTHENTICATED)" in page


def test_search_readiness_never_exposes_credentials(monkeypatch):
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    client = server.test_client()
    missing = client.get("/api/investigation-status")
    assert missing.status_code == 200
    assert missing.get_json()["search_configured"] is False
    assert missing.headers["Cache-Control"] == "no-store"
    monkeypatch.setenv("BRAVE_SEARCH_API_KEY", "super-secret-testing-key")
    configured = client.get("/api/investigation-status")
    assert configured.get_json()["search_configured"] is True
    assert "super-secret-testing-key" not in configured.get_data(as_text=True)


def test_search_readiness_message_visible():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert 'id="searchReadiness"' in page
    assert "/api/investigation-status" in page


def test_quick_summary_api_includes_source_reporting_and_difference():
    client = server.test_client()
    response = client.post("/api/claim-preview", json={
        "claim": "Riyadh airport attack killed 12 people",
        "sources": ["https://www.bbc.com/news/example"],
        "inspected": [
            {"url": "https://www.bbc.com/news/example",
             "passages": ["Officials said the airport attack killed 12 people."]},
            {"url": "https://www.theguardian.com/world/example",
             "passages": ["A later report said 13 people were killed at the airport."]},
        ],
    })
    assert response.status_code == 200
    data = response.get_json()
    assert "WHAT SOURCES SAY" in data["summary"]
    assert "bbc.com reports:" in data["summary"]
    assert "12 and 13 deaths" in data["summary"]
    assert "❔ NOT VERIFIED" in data["summary"]
    assert "INSUFFICIENT EVIDENCE" in data["report"]
    assert response.headers["Cache-Control"] == "no-store"


def test_short_result_visible_and_evidence_collapsed_by_default():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert '<pre id="quickResult"' in page
    assert '<details id="fullWorksheet">' in page
    assert '<details id="researchDetails">' in page
    assert '<details id="evidenceDetails">' in page
    assert "result.summary" in page and "data.summary" in page
    assert "✅ Supported by checked evidence" in page
    assert "❌ Contradicted by checked evidence" in page
    assert "❔ Not yet established" in page


def test_copy_short_result_separately_from_detailed_worksheet():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert 'id="copy" type="button">Copy quick result' in page
    assert 'id="copyDetailed" type="button">Copy full worksheet' in page
    assert "clipboard.writeText($('quickResult').textContent)" in page
    assert "clipboard.writeText($('text').textContent)" in page


def test_new_claim_does_not_inherit_old_sources_or_results():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "const changedClaim=!!savedClaim" in page
    assert "if(changedClaim){$('researchQuery').value='';}" in page
    assert "$('researchLeads').replaceChildren()" in page
    assert "$('claimChecksList').replaceChildren()" in page
    assert "$('quickResult').textContent='❔ Investigation running" in page


def test_statement_check_runs_even_when_no_articles_read():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "records:inspectedRecords" in page
    assert "if(inspectedRecords.length){const response=await fetch('/api/evidence-matrix'" not in page


def test_zero_search_results_finish_with_unverified_statement_report():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "No independent sources found. This is an unverified claim preview, not a completed investigation." in page
    assert "throw Error('No independent sources found." not in page
    assert "records:inspectedRecords" in page
    assert "report=await fetch('/api/claim-preview'" in page


def test_default_web_search_is_short_and_removes_urls():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "function conciseSearchQuestion(raw)" in page
    assert "slice(0,28).join(' ').slice(0,220)" in page
    assert "conciseSearchQuestion(claim)" in page
    assert "conciseSearchQuestion(content)" in page
    assert "||claim.replace(/https?" not in page


def test_clear_button_resets_inspected_sources_and_claim_check_ui():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    clear = page.split("$('clear').addEventListener('click'")[1]
    assert "inspectedRecords=[]" in clear
    assert "$('claimChecksList').replaceChildren()" in clear
    assert "$('comparisonResult').textContent=''" in clear


def test_search_zero_leads_and_unavailable_pages_report_honestly():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "researchSources.length?'Found '" in page
    assert "No independent sources found. This is an unverified claim preview" in page
    assert "Source unavailable; no evidence retrieved." in page
    assert "❔ INVESTIGATION INCOMPLETE" in page
    assert "$('claimChecksList').replaceChildren()" in page


def test_mocked_end_to_end_investigation_from_search_to_reader_report():
    """Exercise real Flask endpoints without depending on external websites."""
    from unittest.mock import patch
    claim = "The airport attack killed 12 people on Saturday. Airlines were warned to avoid Saudi airports."
    source = "https://www.bbc.com/news/test"
    with patch("claim_intake.search_web", return_value={
        "configured": True, "results": [{"url": source, "title": "Airport update"}]
    }), patch("claim_intake.inspect_article", return_value={
        "passages": [
            "The airport attack killed 12 people on Saturday, officials reported.",
            "Airlines were warned to avoid Saudi airports and airspace."
        ]
    }):
        client = server.test_client()
        search = client.post("/api/investigation-search", json={"question": "airport attack Saturday airlines warning"})
        assert search.status_code == 200
        leads = search.get_json()["results"]
        assert len(leads) == 1
        read = client.post("/api/article-inspect", json={
            "url": leads[0]["url"], "query": "airport attack Saturday airlines warning"
        })
        assert read.status_code == 200
        records = [{"url": source, "passages": read.get_json()["passages"]}]
        check = client.post("/api/evidence-matrix", json={"claim": claim, "records": records})
        assert check.status_code == 200
        analysis = check.get_json()
        assert len(analysis["claim_checks"]) == 2
        assert analysis["claim_checks"][0]["related_sources"][0]["url"] == source
        assert all(entry["status"] == "❔ NOT ESTABLISHED" for entry in analysis["claim_checks"])
        preview = client.post("/api/claim-preview", json={
            "claim": claim, "sources": [source], "inspected": records
        })
        assert preview.status_code == 200
        result = preview.get_json()
        assert "bbc.com reports:" in result["summary"]
        assert "❔ NOT VERIFIED" in result["summary"]
        assert result["report"].endswith("INSUFFICIENT EVIDENCE — NOT VERIFIED")
        assert preview.headers["Cache-Control"] == "no-store"


def test_empty_source_end_to_end_explains_missing_evidence():
    client = server.test_client()
    claim = "A public policy was approved on Tuesday."
    matrix = client.post("/api/evidence-matrix", json={"claim": claim, "records": []})
    assert matrix.status_code == 200
    assert matrix.get_json()["claim_checks"][0]["source_relation"] == "NO RELATED PASSAGE FOUND"
    report = client.post("/api/claim-preview", json={"claim": claim, "sources": [], "inspected": []})
    assert report.status_code == 200
    assert "No source pages have been checked" in report.get_json()["summary"]
    assert "❔ NOT VERIFIED" in report.get_json()["summary"]


def test_beta_legend_marks_green_red_verdicts_as_inactive():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "green-tick and red-cross labels explain future evidence classifications" in page
    assert "they are not active verdicts" in page
    assert "Source matches do not establish truth or falsehood" in page


def test_submitted_original_link_is_identified_as_uninspected():
    client = server.test_client()
    response = client.post("/api/claim-preview", json={
        "claim":"Some claim worth examining about an airport.",
        "sources":[],
        "original_url":"https://youtu.be/0gm4wen2XE4",
        "inspected": []
    })
    assert response.status_code == 200
    worksheet = response.get_json()["report"]
    assert "ORIGINAL LINK SUPPLIED BY USER" in worksheet
    assert "https://youtu.be/0gm4wen2XE4" in worksheet
    assert "has not been inspected or authenticated" in worksheet


def test_research_warning_clearly_distinguishes_research_from_fact_verdict():
    page = server.test_client().get("/investigate").get_data(as_text=True)
    assert "Automated research and cautious statement matching are available" in page
    assert "original_url:$('source').value.trim()" in page
