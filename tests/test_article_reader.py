from unittest.mock import patch
from source_reader import is_readable_article, inspect_article

class Response:
    headers = {"Content-Type": "text/html; charset=utf-8"}
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit):
        return b"<html><p>Oxford Mail published a Bicester march article. Bicester march was discussed by residents.</p></html>"

class Transport:
    def open(self, request, timeout): return Response()

def test_article_rejects_untrusted_hosts():
    for url in ("https://127.0.0.1", "http://www.oxfordmail.co.uk/a",
                "https://www.oxfordmail.co.uk.evil.invalid/a",
                "https://www.oxfordmail.co.uk:444/a"):
        assert not is_readable_article(url)

def test_article_passages_remain_unverified():
    with patch("source_reader.is_readable_article", return_value=True):
        result = inspect_article("https://www.oxfordmail.co.uk/test", "Bicester march", opener=Transport())
    assert result["passages"]
    assert "NOT INDEPENDENTLY VERIFIED" in result["assessment"]
