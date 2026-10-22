"""Run with: python -m unittest discover -s tests -p 'test_usage_stats.py'"""
import base64
import importlib
import os
import unittest
from unittest.mock import patch

from flask import Flask

import usage_stats

class UsageDashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.register_blueprint(usage_stats.usage_stats)
        self.client = self.app.test_client()
        self.password = "a-long-private-password-for-tests"
        self.env = patch.dict(os.environ, {"USAGE_STATS_PASSWORD": self.password})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def _auth(self, pwd):
        token = base64.b64encode(("owner:" + pwd).encode()).decode()
        return {"Authorization": "Basic " + token}

    def test_requires_authentication(self):
        self.assertEqual(401, self.client.get("/private/usage").status_code)
        self.assertEqual(401, self.client.get("/private/usage", headers=self._auth("wrong")).status_code)

    def test_returns_saved_counts_without_questions(self):
        sample = [
            {"created_at": "2026-10-18T13:00:00Z", "result_count": 15, "had_source_errors": False},
            {"created_at": "2026-10-19T21:00:00Z", "result_count": 8, "had_source_errors": True},
        ]
        with patch.object(usage_stats, "_fetch_rows", return_value=sample):
            response = self.client.get("/private/usage", headers=self._auth(self.password))
        self.assertEqual(200, response.status_code)
        body = response.get_json()
        self.assertEqual(2, body["recorded_successful_searches"])
        self.assertEqual(1, body["searches_with_source_errors"])
        self.assertEqual(23, body["total_retrieved_records"])
        self.assertEqual("no-store", response.headers["Cache-Control"])
        self.assertNotIn("question", str(body))

    def test_missing_database_returns_503_not_data(self):
        with patch.object(usage_stats, "_fetch_rows", side_effect=RuntimeError("missing credentials")):
            response = self.client.get("/private/usage", headers=self._auth(self.password))
        self.assertEqual(503, response.status_code)

if __name__ == "__main__":
    unittest.main()
