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
