import copy
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from report_safety import assess_paid_draft

NOW = datetime(2026, 10, 19, tzinfo=timezone.utc)
RECORD = {"source": "GOV.UK", "url": "https://www.gov.uk/publications/housing",
          "title": "Housing support", "description": "Housing support reached 100 families.",
          "date": "2026-10-01"}


class SafetyTests(unittest.TestCase):
    def assess(self, records=None, claims=None):
        return assess_paid_draft("housing support", [RECORD] if records is None else records, claims, now=NOW)

    def test_official_locator_is_not_content_verification(self):
        result = self.assess()
        self.assertEqual(result["evidence"][0]["provenance"], "official_locator")
        self.assertFalse(result["evidence"][0]["content_verified"])
        self.assertFalse(result["release_allowed"])
        self.assertFalse(result["payments_enabled"])

    def test_deceptive_and_invalid_urls(self):
        for url in ("https://www.gov.uk.evil.test/x", "https://gov.uk@evil.test/x",
                    "http://www.gov.uk/x", "https://www.gov.uk:444/x", "https://www.gov.uk/",
                    "https://127.0.0.1/x", "https://[invalid", "https://www.gov.uk:bad/x"):
            with self.subTest(url=url):
                self.assertEqual(self.assess([{**RECORD, "url": url}])["evidence"][0]["provenance"], "untrusted_locator")

    def test_wrong_publisher(self):
        self.assertIn("untrusted_provenance", self.assess([{**RECORD, "source": "UK Parliament"}])["review_reasons"])

    def test_currency(self):
        for date, reason in ((None, "publication_date_unknown"), ("bad", "publication_date_unknown"),
                             ("2027-01-01", "future_publication_date"), ("2015-01-01", "older_source_check_currency")):
            with self.subTest(date=date):
                self.assertIn(reason, self.assess([{**RECORD, "date": date}])["review_reasons"])

    def test_legislation_requires_current_status_review(self):
        r = {**RECORD, "source": "legislation.gov.uk", "url": "https://www.legislation.gov.uk/ukpga/2015/15"}
        self.assertIn("legislation_current_status_not_checked", self.assess([r])["review_reasons"])

    def test_irrelevant_and_empty_evidence(self):
        self.assertIn("weak_or_unknown_relevance", self.assess([{**RECORD, "title": "Fishing", "description": "Boats"}])["review_reasons"])
        self.assertIn("no_substantive_text", self.assess([{**RECORD, "description": ""}])["review_reasons"])
        self.assertIn("no_evidence", self.assess([])["review_reasons"])
        self.assertIn("claim_inventory_missing", self.assess()["review_reasons"])

    def test_claims_cannot_pass_on_citation_alone(self):
        claims = [{"text": "Housing support reached 999 families.", "evidence": [{"record_id": "E1", "quote": RECORD["description"]}]}]
        self.assertEqual(self.assess(claims=claims)["claims"][0]["status"], "unsupported")
        claims[0]["evidence"][0]["quote"] = claims[0]["text"]
        self.assertEqual(self.assess(claims=claims)["claims"][0]["status"], "unsupported")

    def test_exact_excerpt_still_needs_review(self):
        claims = [{"text": RECORD["description"], "evidence": [{"record_id": "E1", "quote": RECORD["description"]}]}]
        result = self.assess(claims=claims)
        self.assertEqual(result["claims"][0]["status"], "excerpt_match_needs_review")
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["release_allowed"])
        claims[0]["evidence"][0]["record_id"] = "E999"
        self.assertEqual(self.assess(claims=claims)["claims"][0]["status"], "unsupported")

    def test_no_mutation_and_reproducible_digest(self):
        original = copy.deepcopy(RECORD)
        a = self.assess()["evidence"][0]["snapshot_sha256"]
        self.assertEqual(a, self.assess()["evidence"][0]["snapshot_sha256"])
        self.assertNotEqual(a, self.assess([{**RECORD, "description": "Changed"}])["evidence"][0]["snapshot_sha256"])
        self.assertEqual(RECORD, original)

    def test_invalid_input(self):
        for claims in ([{}], [{"text": "test", "evidence": "E1"}], "bad"):
            with self.assertRaises(ValueError):
                self.assess(claims=claims)


class FlaskRegressionTests(unittest.TestCase):
    def setUp(self):
        import server
        self.module = server
        self.client = server.server.test_client()

    def test_free_homepage_and_javascript(self):
        for path in ("/", "/johnsmythe-v1.js", "/request-report", "/report-request.js", "/seller-details"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)

    def test_free_research_partial_sources_and_exports(self):
        with patch.multiple(self.module, search_parliament=lambda *a, **k: [],
                            search_government=lambda *a, **k: [copy.deepcopy(RECORD)],
                            search_legislation=lambda *a, **k: [],
                            search_statistics=lambda *a, **k: [], save_test_record=lambda *a, **k: False):
            response = self.client.post("/api/research", json={"question": "housing support"})
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["report"]["retrieved_count"], 1)
        self.assertFalse(data["report"]["paid_draft_safety"]["release_allowed"])
        for format_name, signature in (("json", b"{"), ("pdf", b"%PDF"), ("docx", b"PK")):
            with self.subTest(format_name=format_name):
                export = self.client.post("/api/export/" + format_name, json=data)
                self.assertEqual(export.status_code, 200)
                self.assertTrue(export.data.startswith(signature))

    def test_unconfigured_seller_does_not_invent_identity(self):
        with patch.dict(self.module.server.config, {"SELLER_DETAILS": {"legal_name":"", "business_address":"", "contact_email":""}}):
            response = self.client.get("/seller-details")
        self.assertIn(b"have not been configured", response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_seller_configuration_is_rendered_as_escaped_text(self):
        seller = {"legal_name":"Synthetic Test Person", "business_address":"<script>fixture</script>", "contact_email":"test@example.invalid"}
        with patch.dict(self.module.server.config, {"SELLER_DETAILS":seller}):
            response = self.client.get("/seller-details")
        self.assertIn(b"Synthetic Test Person", response.data)
        self.assertIn(b"&lt;script&gt;fixture&lt;/script&gt;", response.data)
        self.assertNotIn(b"<script>fixture</script>", response.data)

    def test_source_outage_flagged(self):
        def outage(*a, **k):
            raise RuntimeError("Source unavailable")
        with patch.multiple(self.module, search_parliament=lambda *a, **k: [],
                            search_government=outage, search_legislation=lambda *a, **k: [],
                            search_statistics=lambda *a, **k: [], save_test_record=lambda *a, **k: False):
            result = self.client.post("/api/research", json={"question": "housing"})
        self.assertEqual(result.status_code, 200)
        self.assertIn("incomplete_source_coverage", result.get_json()["report"]["paid_draft_safety"]["review_reasons"])

    def test_paid_release_and_payments_blocked(self):
        for path in ("/api/paid-report", "/api/payments/checkout"):
            self.assertEqual(self.client.post(path, json={"approved": True}).status_code, 403)
        for format_name in ("json", "docx", "pdf"):
            self.assertEqual(self.client.post("/api/export/" + format_name, json={"report": {}, "tier": "paid", "approved": True}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
