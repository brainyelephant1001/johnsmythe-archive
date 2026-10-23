from io import BytesIO
from unittest.mock import patch
from source_reader import inspect_source, is_allowed

class Reply:
    headers = {"Content-Type": "text/html; charset=utf-8"}
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, n): return b"<html><script>ignore</script><p>The council approved the planning application on June 15.</p></html>"

class Opener:
    def open(self, request, timeout): return Reply()

def test_official_host_restrictions():
    assert is_allowed("https://www.gov.uk/government")
    assert is_allowed("https://hansard.parliament.uk/Commons")
    for url in ["http://www.gov.uk", "https://gov.uk.evil.example", "https://127.0.0.1",
                "https://www.gov.uk:8443", "https://person@www.gov.uk", "https://example.org"]:
        assert not is_allowed(url)

def test_source_reader_extracts_but_does_not_verify():
    result = inspect_source("https://www.gov.uk/example", "council planning application", opener=Opener())
    assert result["passages"]
    assert "council approved" in result["passages"][0]
    assert "ignore" not in result["passages"][0]
    assert "NOT VERIFIED" in result["assessment"]
