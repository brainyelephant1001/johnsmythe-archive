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


def test_large_article_is_bounded_but_still_extracts_candidate_passages():
    from source_reader import MAX_ARTICLE_RESPONSE
    class LargeResponse:
        headers = {"Content-Type": "text/html; charset=utf-8"}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit):
            assert limit == MAX_ARTICLE_RESPONSE + 1
            return (b"<p>Riyadh airport incident prompted an aviation warning.</p>"
                    + b"<script>" + b"x" * (MAX_ARTICLE_RESPONSE + 100))
    class LargeTransport:
        def open(self, request, timeout): return LargeResponse()
    with patch("source_reader.is_readable_article", return_value=True):
        result = inspect_article("https://www.bbc.com/news/example",
                                 "Riyadh airport warning", opener=LargeTransport())
    assert result["truncated"] is True
    assert result["passages"]
    assert "PARTIAL" in result["assessment"]


def test_article_whitespace_separates_passages():
    class MultipleResponse:
        headers = {"Content-Type": "text/html"}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit):
            return b"<p>Riyadh airport authorities issued a warning. Riyadh airport officials reported an update.</p>"
    class MultipleTransport:
        def open(self, request, timeout): return MultipleResponse()
    with patch("source_reader.is_readable_article", return_value=True):
        result = inspect_article("https://www.bbc.com/news/example",
                                 "Riyadh airport warning", opener=MultipleTransport())
    assert result["truncated"] is False
    assert len(result["passages"]) == 2


def test_article_ignores_navigation_and_login_prompts():
    from source_reader import _article_passages
    html = b"""<html><nav><p>Riyadh airport attack 12 injured navigation links</p></nav>
    <p>Thank you for registering. Riyadh airport article login page.</p>
    <article><h1>Riyadh airport attacked on Saturday</h1>
    <p>Riyadh airport officials reported twelve deaths in Saturday's attack.</p>
    <p>Saudi authorities confirmed the Riyadh airport had received emergency crews.</p></article></html>"""
    passages, _ = _article_passages(html, "Riyadh airport Saturday attack")
    assert any("twelve deaths" in passage for passage in passages)
    assert not any("navigation" in passage or "Thank you" in passage for passage in passages)
