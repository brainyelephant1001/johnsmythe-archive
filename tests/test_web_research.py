import json
from unittest.mock import patch
from web_research import search_web

class Response:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit):
        return json.dumps({"web":{"results":[
          {"url":"https://www.oxfordmail.co.uk/a","title":"Bicester march","description":"Reporting"},
          {"url":"https://www.oxfordmail.co.uk/a","title":"duplicate"},
          {"url":"http://unsafe.example","title":"insecure"},
          {"url":"https://fake.example:444/page","title":"wrong port"},
          {"url":"https://person@fake.example/path","title":"userinfo"}
        ]}}).encode()

def fake_open(req, timeout):
    assert req.full_url.startswith("https://api.search.brave.com/")
    assert req.get_header("X-subscription-token") == "test-key"
    return Response()

def test_no_search_key_fails_clearly():
    with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": ""}):
        response = search_web("Oxford Mail Bicester")
        assert not response["configured"]
        assert response["results"] == []

def test_search_returns_distinct_unverified_web_leads():
    with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": "test-key"}):
        result = search_web("Oxford Mail Bicester", transport=fake_open)
        assert result["configured"]
        assert len(result["results"]) == 1
        assert result["results"][0]["source"] == "Wider web — unreviewed"
